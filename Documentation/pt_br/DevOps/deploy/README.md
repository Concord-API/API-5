# Deploy

A frente de Deploy leva a release do GitHub até o servidor do cliente: instala ou atualiza o Ratio
sem tirar o sistema do ar, confere a versão nova antes de ela atender o usuário e volta para a
versão anterior quando algo dá errado. Ela também mantém a VM de homologação que simula o servidor
do cliente.

Veja a versão em inglês [aqui](../../../DevOps/deploy/README.md).

| | |
| --- | --- |
| Construída por | `IsaacOliveiraSouza` |
| Repositórios | [API5-Backend](https://github.com/Concord-API/API5-Backend) (scripts de instalação em [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy) e releases da API), [API5-Frontend](https://github.com/Concord-API/API5-Frontend) (releases do web), [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) (carga) |
| Tasks | [DVP-09](https://github.com/Concord-API/API-5/issues/256), [DVP-10](https://github.com/Concord-API/API-5/issues/255), [DVP-11](https://github.com/Concord-API/API-5/issues/257), [DVP-13](https://github.com/Concord-API/API-5/issues/182), [DVP-68](https://github.com/Concord-API/API-5/issues/380), [DVP-88](https://github.com/Concord-API/API-5/issues/449) |
| Atualizada em | 09/12/2026 |

## Visão geral

A frente faz quatro coisas:

1. **Leva a release até o servidor:** copia os zips da release para uma pasta do servidor e confere
   o hash de cada um.
2. **Instala ou atualiza o Ratio sem tirar o sistema do ar:** sobe a versão nova ao lado da que está
   no ar, ensaia e só então troca.
3. **Volta para a versão anterior:** sozinha, se a instalação falhar, ou com um clique, se a versão
   nova der problema depois.
4. **Mantém a homologação:** uma VM com Windows Server 2022, IIS e PostgreSQL 16 que reproduz o
   servidor do cliente.

**O time não acessa o servidor do cliente**, a **máquina principal**, onde o Ratio roda. Ele acessa
só uma **máquina secundária**, na rede do cliente e com internet. Dali, o `enviar-ratio.bat` grava
na pasta compartilhada `ratio-entrada` da principal, e esse é o único contato do time com a
produção. Na principal, quem roda tudo é a TI do cliente: a instalação, o voltar versão, a carga do
`dw` e o monitoramento. Por isso o deploy é disparado por pessoas, com dois arquivos `.bat`: o
"automático" está no que acontece depois do clique, quando o script confere, instala, ensaia, troca
e, se precisar, desfaz sozinho.

No resto desta doc, "servidor" é a máquina principal.

Onde a frente entra no processo:

1. Merge na `main`.
2. Os workflows `Backend Release` e `Frontend Release` publicam os zips e os `.sha256` no GitHub
   Releases. Isso é da frente de [CI](../ci/README.md#release-do-backend-e-do-frontend).
3. **Deploy:** na máquina secundária, uma pessoa do time monta a pasta de releases e roda o
   `enviar-ratio.bat`, que grava na pasta de entrada do servidor.
4. **Deploy:** a TI do cliente roda o `instalar-ratio.bat` no servidor.

Do que a frente depende:

- **[CI](../ci/README.md) (`victorgsnogueira`):** o nome e o formato dos artefatos:
  `ratio-api-<tag>-win-x64.zip` e `ratio-web-<tag>.zip`, cada um com o seu `.sha256`.
- **Pipeline:** a release `load-<data>-<versão do schema>` com a carga do `dw`
  ([release da carga](../ci/README.md#release-da-carga-pipeline)).
- **Backend:** a API roda as migrations ao subir (DbUp, no `DatabaseMigrationService`) e expõe o
  `/health` e o `/health/ready`.
- **Cliente:** fornece o PostgreSQL na especificação do time e o Windows Server com IIS.

Com quem conversa: **[Monitoramento](../monitoring/README.md) (`thiagosabreu`)**. Os scripts de
`observability/` rodam no mesmo servidor, depois do primeiro deploy (DVP-68).

O que quebra se a frente parar:

- nenhuma versão nova chega ao cliente;
- não há caminho seguro para voltar uma versão;
- a homologação deixa de reproduzir o servidor do cliente, e os erros de instalação só aparecem no
  cliente.

## O que existe

### Pacote de instalação

Os scripts estão na pasta [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy)
do API5-Backend, com um `README.md` curto que aponta para esta doc. Os MSIs de pré-requisito não
ficam no repositório: são baixados dos links oficiais (ver [Referências](#referências)).

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `enviar-ratio.bat` e `enviar-ratio.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy) | 1º `.bat`. Roda na máquina secundária: copia instalador, versão e pré-requisitos para a pasta de entrada do servidor e confere o hash. Não copia a carga |
| `instalar-ratio.bat` e `instalar-ratio.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy) | 2º `.bat`. Roda no servidor: instala ou atualiza em 8 etapas, sem parar o site |
| `voltar-versao.bat` e `voltar-versao.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy); o instalador copia para `C:\Ratio\` | volta para a versão guardada, sem parar o site |
| `ratio-comum.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy); o instalador copia para `C:\Ratio\` | funções que os três scripts usam: log, estado, serviços, IIS e testes HTTP |
| `web.config` (modelo) | [`deploy/web.config`](https://github.com/Concord-API/API5-Backend/blob/main/deploy/web.config) | regras do IIS; o instalador troca `__PORTA_API__` pela porta do slot |
| `enviar-para-producao.bat` | pasta de releases da demo, fora do repositório | atalho que chama o `enviar-ratio.bat` com o destino preenchido |
| Pasta de releases | máquina secundária, por exemplo `ratio-releases\` | `enviar-ratio.*` na raiz, `instalador\`, `pre-requisitos\` e uma pasta por versão, com o nome da tag da API (`<tag-api>\`), com um `ratio-api-*` e um `ratio-web-*` e os `.sha256`. O envio e o instalador só reconhecem pastas no formato `vX.Y.Z` |
| Pré-requisitos | `ratio-releases\pre-requisitos\` | `rewrite_amd64_en-US.msi` (URL Rewrite 2.1), `requestRouter_amd64.msi` (ARR 3.0) e `MicrosoftEdgeEnterpriseX64.msi` |
| `web.config` do frontend | [`API5-Frontend/ratio/apps/web/public/web.config`](https://github.com/Concord-API/API5-Frontend/blob/main/ratio/apps/web/public/web.config) | vai dentro do `ratio-web-*.zip`, com a API fixa em `127.0.0.1:5000`. **O instalador sobrescreve** com o modelo |

### No cliente

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| Máquina secundária | rede do cliente, com internet | de onde o time baixa as releases e roda o envio. A forma de o time acessá-la não muda o processo |
| Pasta de entrada | servidor, `C:\RatioEntrada`, compartilhada como `ratio-entrada` (SMB, porta 445) | destino do 1º `.bat` e de onde se roda o 2º; é também por ela que chegam o zip da carga e os artefatos do monitoramento |
| Serviço `RatioApi-A` | Windows, `127.0.0.1:5001`, conta `NT SERVICE\RatioApi-A` | API do slot A |
| Serviço `RatioApi-B` | Windows, `127.0.0.1:5002`, conta `NT SERVICE\RatioApi-B` | API do slot B |
| Site `Ratio` | IIS, porta 80, pool `Ratio` (sem .NET gerenciado) | serve o `web\` da versão ativa; o `web.config` repassa `api/*` e `health*` para a porta do slot ativo |
| Site `Ratio-previa` | IIS, `127.0.0.1:8090` | existe só durante a instalação e o voltar versão: ensaio da versão nova antes da troca |
| `Default Web Site` | IIS | parado e com `serverAutoStart False` pelo instalador |
| Regra `Ratio API` | `web.config` | `^(api/.*\|health(/.*)?)$` → `http://127.0.0.1:<porta>/{R:1}` (proxy reverso) |
| Regra `Ratio SPA` | `web.config` | o que não for arquivo nem pasta vai para `/index.html` (rotas do frontend) |
| Cabeçalhos e cache | `web.config` | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` e `Referrer-Policy: same-origin`; remove `X-Powered-By`. Cache desligado (`DisableCache`), menos em `assets`, com cache de 365 dias |
| Proxy do ARR | `system.webServer/proxy` no `applicationHost.config` | `enabled=True`, `preserveHostHeader=True`, `reverseRewriteHostInResponseHeaders=False` |
| Firewall | regra `IIS-WebServerRole-HTTP-In-TCP` | só a porta 80 aberta para a rede; a API e o banco ficam só em loopback |
| Pastas das versões | `C:\Ratio\versoes\<versão>-<slot>-<data>\{api,web}` | uma pasta por instalação; ficam só as duas que o `estado.json` cita |
| `estado.json` | `C:\Ratio\estado.json` | `ativo` e `anterior` (`versao`, `slot`, `pasta`) e `atualizadoEm` |
| Logs | `C:\ProgramData\Ratio\logs\` | `instalacao-<data>.log`, `voltar-versao-<data>.log`, `ratio-A-*.log` e `ratio-B-*.log` (Serilog, um por dia) |
| `ConexaoBanco` | registro, `HKLM\SOFTWARE\Ratio`, só administradores e SYSTEM leem | a conexão com o banco, gravada na 1ª instalação e copiada para cada serviço |
| Variáveis dos serviços | registro, `HKLM\SYSTEM\CurrentControlSet\Services\RatioApi-<slot>\Environment` | `ASPNETCORE_ENVIRONMENT=Production`, `ConnectionStrings__Ratio`, `Kestrel__Endpoints__Http__Url` e `Serilog__WriteTo__0__Args__path`. O instalador regrava essa lista inteira a cada troca |
| `OpenTelemetry__Endpoint` | **ainda não é definido** | com a DVP-68, o `Install-Observability.ps1` grava `http://127.0.0.1:4317` em `HKLM\SOFTWARE\Ratio` e o instalador põe o valor nos dois serviços. Hoje, definido à mão, se perde na troca seguinte |

O serviço do slot ativo fica com início `delayed-auto`; o outro fica `demand` (parado), guardando a
versão anterior. Os dois reiniciam sozinhos se caírem: `restart/5000/restart/5000/restart/30000`.

### Homologação

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| VM `ratio-ws` | VirtualBox no computador de `IsaacOliveiraSouza`, fora de repositório; acessada localmente, pela rede host-only do VirtualBox | Windows Server 2022 que simula o servidor do cliente |
| VM `ratio-demo` | clone da `ratio-ws` no ponto "pronto para demo", empacotado em `demo-ratio.7z` (local) | cópia que dá para levar para apresentar ou testar em outro computador |
| Credenciais da VM | `ratio-ws-credenciais.txt` no computador de `IsaacOliveiraSouza` e `senhas-da-vm.txt` no pacote da demo | Administrator da VM, superusuário `postgres` e usuário `ratio_api` |

### Releases, monitoramento e URLs

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| Releases da API e do web | [API5-Backend](https://github.com/Concord-API/API5-Backend/releases) e [API5-Frontend](https://github.com/Concord-API/API5-Frontend/releases) | `ratio-api-<tag>-win-x64.zip`, `ratio-web-<tag>.zip` e os `.sha256` |
| Release da carga | [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline/releases), tags `load-<AAAAMMDD>-<VNNN>` | `ratio-load-<tag>.zip`, `.sha256` e `ratio-load.manifest.json` |
| Observabilidade | [`API5-Backend/observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability), da frente de [Monitoramento](../monitoring/README.md) | `Get-ObservabilityArtifacts.ps1`, `Install-Observability.ps1`, `Initialize-PostgresMonitoring.ps1` e `Reset-GrafanaAdminPassword.ps1`; Grafana em `127.0.0.1:3000`, publicado em `/monitoramento/` |
| URLs | `http://<servidor>/` | o site, `/tema/<id>`, `/api/themes`, `/health` e `/health/ready` |

O deploy não usa GitHub Actions, secrets nem variáveis de repositório, nem tarefa agendada: quem
dispara a instalação é uma pessoa (ver [Decisões](#entrega-por-dois-bat-disparados-por-pessoas-dvp-10)).

## Como funciona

### Gatilho, entrada e saída

- **Gatilho:** uma pessoa. O time roda o envio na máquina secundária e a TI do cliente roda a
  instalação no servidor.
- **Entrada:** uma pasta com o nome da tag da API, com `ratio-api-*-win-x64.zip`, `ratio-web-*.zip`
  e os `.sha256`. A API e o web têm tags próprias: o pacote `v2.6.0` usado na VM tinha a API
  `v2.6.0` e o web `v2.4.0`, e a release `v1.0.0` do Frontend publicou o `ratio-web-v0.8.0.zip`.
- **Saída:** a versão nova no ar no site `Ratio`, a anterior guardada no outro slot, o
  `estado.json` atualizado e o log `instalacao-<data>.log`.

```mermaid
flowchart TD
    A["Merge na main"] --> B["Backend Release e Frontend Release:<br/>zips e .sha256 no GitHub"]
    B --> C["Time, na máquina secundária:<br/>gh release download"]
    C --> D["enviar-ratio.bat:<br/>copia e confere o hash"]
    D --> E["Servidor: pasta de entrada"]
    E --> F["TI do cliente: instalar-ratio.bat,<br/>etapas 1 a 5: servidor, Edge,<br/>arquivos, banco e IIS"]
    F -->|falta algo| X["Para sem alterar nada"]
    F --> G["Etapa 6: sobe a versão no slot livre;<br/>a API migra o banco"]
    G -->|falhou| Y["Desfaz o slot;<br/>o site continua igual"]
    G --> H["Etapa 7: ensaio no Ratio-previa"]
    H -->|falhou| Y
    H --> I["Etapa 7: troca a pasta do site Ratio<br/>e testa pela porta 80"]
    I -->|falhou| Z["Volta a pasta e desfaz o slot"]
    I --> J["Etapa 7: espera 10 s, para o slot antigo<br/>e grava o estado.json"]
    J --> K["Etapa 8: verificação final"]
    K -.->|se precisar| R["voltar-versao.bat:<br/>volta ao slot guardado"]
```

### Quem roda o quê

| Quem | Onde | Conta | O que roda |
| --- | --- | --- | --- |
| Time | máquina secundária | `ratio-envio`, conta local: só escrita em `ratio-entrada`, sem administrador | monta a pasta de releases e roda o `enviar-ratio.bat`; baixa a carga e os artefatos do monitoramento e leva para a pasta de entrada |
| DBA do cliente | banco do cliente | superusuário do PostgreSQL | prepara o banco antes da primeira instalação |
| TI do cliente | servidor | administrador | a preparação única (primeira instalação) e o monitoramento. **Hoje também as atualizações e o voltar versão**, porque os scripts exigem administrador |
| TI do cliente | servidor | usuário do banco, com `psql`, sem administrador do Windows | a carga do `dw` |
| TI do cliente | servidor | `ratio-operador`, conta local, com acesso limitado | as atualizações e o voltar versão, **quando os scripts rodarem sem administrador** (ver [Rodar sem administrador](#rodar-sem-administrador)) |

### O envio: `enviar-ratio.bat`

Roda na máquina secundária, com o destino como argumento e, opcionalmente, a versão. Faz 4 etapas:

1. confere a origem: os scripts em `instalador\`, a pasta `pre-requisitos\` e a pasta da versão, a
   `vX.Y.Z` mais nova ou a pedida, com um zip da API e um do web, cada um com o seu `.sha256`;
2. testa a escrita no destino e cria a pasta, se ela não existir;
3. copia com `robocopy /E /Z /R:3 /W:5`: `instalador\` para a raiz do destino, a versão para
   `<destino>\<versão>` e `pre-requisitos\` para `<destino>\pre-requisitos`;
4. confere cada arquivo contra a origem e cada zip contra o `.sha256`.

Em qualquer falha, sai com código 1 e uma linha `ERRO`. O log fica na máquina secundária, em
`%TEMP%\ratio-envio-<data>.log`.

### A instalação: `instalar-ratio.bat`

Roda no servidor, a partir da pasta de entrada, e pede elevação. Faz 8 etapas:

| Etapa | O que faz |
| --- | --- |
| 1. Servidor | confere administrador, Windows Server 2019 ou mais novo (recusa o Windows de estação) e 5 GB livres em `C:`. Para se encontrar o serviço `RatioApi`, de uma instalação no formato antigo. Lê o `estado.json` |
| 2. Navegador | confere o Edge 111 ou mais novo; se faltar, instala o MSI de `pre-requisitos\` (`-ForcarEdge` força) |
| 3. Arquivos | escolhe a pasta `vX.Y.Z` mais nova (ou a de `-Versao`), exige um zip da API e um do web e confere o hash de cada um. Confere também o `web.config`, o `voltar-versao.*` e os MSIs do URL Rewrite e do ARR. Se a versão já é a ativa, para com "nada a fazer" (`-Reinstalar` força) |
| 4. Banco | usa a conexão gravada ou pergunta (`-BancoServidor`, `-BancoPorta`, `-BancoNome`, `-BancoUsuario`, `-BancoSenha`, `-ReconfigurarBanco`) e testa o TCP. Se houver `psql` no servidor, confere PostgreSQL 16 ou mais novo, `unaccent`, `pg_trgm` e a permissão de `CREATE`; sem `psql`, só avisa |
| 5. IIS | features, URL Rewrite, ARR, proxy, pool, `Default Web Site` parado e firewall da porta 80 |
| 6. Slot livre | extrai numa pasta nova, gera o `web.config` com a porta do slot, configura o serviço do slot livre (o A, na primeira instalação), sobe e espera até 90 s pelo `/health`. Depois confere o `/health/ready`: sem carga, só avisa; mas, se a versão no ar tem carga e a nova não, para com "banco diferente?". Se falhar, desfaz o slot e não toca no site |
| 7. Troca | ensaia no `Ratio-previa` (`/`, `/tema/1`, `/health` e `/api/themes`). Na primeira instalação, cria o site `Ratio` na porta 80; nas seguintes, troca o `physicalPath` do site. Testa pela porta 80, espera 10 s e para o slot antigo. Por fim, grava o `estado.json` e a conexão no registro, copia o `voltar-versao.*` e o `ratio-comum.ps1` para `C:\Ratio` e apaga as pastas de versão que o `estado.json` não cita. Se falhar depois da troca, volta o `physicalPath` e desfaz o slot |
| 8. Verificação | testa de novo pelo IIS e confere o slot ativo rodando e automático e a API só em loopback. Só verifica: se falhar aqui, a troca já foi feita, e o caminho é o [voltar versão](#voltar-para-a-versão-anterior) |

As etapas 1 a 5 só conferem e preparam: se algo falta, o script para antes de mexer no que está no
ar. Ao subir no slot novo, a API roda as migrations pendentes (DbUp) no banco.

### Os dois slots

Existem sempre dois serviços da API, `RatioApi-A` na porta 5001 e `RatioApi-B` na 5002. Um está no
ar e o outro guarda a versão anterior, parado. A versão nova sempre entra no slot parado, e a troca
é feita mudando a pasta (`physicalPath`) do site `Ratio` para a pasta da versão nova, cujo
`web.config` aponta para a porta do slot novo. O IIS passa a usar a pasta nova na requisição
seguinte, sem reiniciar o site.

O `estado.json` diz qual slot está ativo e qual guarda a anterior, e cada slot aponta para a sua
pasta em `C:\Ratio\versoes\`. Por isso cada instalação cria uma pasta nova, `<versão>-<slot>-<data>`,
e as que o `estado.json` não cita mais são apagadas.

### Voltar versão: `voltar-versao.bat`

Fica em `C:\Ratio\` depois da primeira instalação. Faz 4 etapas:

1. confere se existe uma versão `anterior` no `estado.json` e se a pasta dela ainda está em
   `C:\Ratio\versoes\`. Depois pergunta S/N; `-Sim` pula a pergunta;
2. reaponta o serviço do slot anterior para a pasta guardada, com a conexão do registro, sobe e
   espera até 90 s pelo `/health`. Se falhar, para o serviço e nada muda;
3. ensaia no `Ratio-previa`, troca o `physicalPath` e testa pela porta 80. Espera 10 s, para o slot
   atual e inverte `ativo` e `anterior` no `estado.json`. Se falhar depois da troca, volta o site
   para a versão atual;
4. testa de novo pelo IIS (verificação final).

**O banco não volta:** só a aplicação.

### Banco e carga

O banco é do cliente: o time especifica e o DBA do cliente cria. A API cria e atualiza o schema
sozinha ao subir. A carga do `dw` é um passo à parte, feito com `psql`, e não está no instalador (ver
[Carregar uma carga nova do `dw`](#carregar-uma-carga-nova-do-dw)).

### Configuração fora do pacote

Nada da configuração do servidor fica dentro da pasta da versão, que é descartável. A conexão com o
banco fica em `HKLM\SOFTWARE\Ratio\ConexaoBanco` e é copiada para as variáveis de ambiente de cada
serviço (`Environment`). Assim, trocar de versão não perde configuração.

O `Configurar-Servico`, no `ratio-comum.ps1`, regrava o `Environment` do serviço inteiro, com uma
lista fixa de 4 variáveis. Ele roda no slot novo a cada instalação e no slot anterior a cada voltar
versão. **Uma variável posta à mão no serviço se perde na troca seguinte:** o que precisar valer
sempre tem que entrar nessa lista.

## Decisões

### IIS com URL Rewrite e ARR como proxy reverso

- **Contexto:** o cliente exige IIS.
- **Alternativas:** NGINX com o WinSW, no primeiro rascunho de 21/10.
- **Por quê:** é a exigência do cliente.
- **Consequências:** dois MSIs a mais em `pre-requisitos\` e um `web.config` por versão.

### Entrega por dois `.bat`, disparados por pessoas (DVP-10)

- **Contexto:** o time não acessa o servidor do cliente; só grava na pasta de entrada dele, a
  partir da máquina secundária.
- **Alternativas:** um workflow do GitHub levando a release com secrets, que era o texto original da
  DVP-10; uma tarefa agendada aplicando a versão no boot, no desenho de 21/10.
- **Por quê:** sem acesso, nenhum processo do time alcança o servidor. Os `.bat` funcionam igual na
  VM e no cliente.
- **Consequências:** não há secrets nem workflow de deploy. O "automático" está dentro do servidor
  (conferência, troca e rollback), não no gatilho.

### Blue-green com dois serviços fixos e troca do `physicalPath`

- **Contexto:** atualizar sem tirar o sistema do ar.
- **Alternativas:** parar, trocar e subir, no primeiro rascunho.
- **Por quê:** a troca do `physicalPath` vale na requisição seguinte. Medido: 0 falhas durante as
  trocas.
- **Consequências:** duas portas, o `estado.json` e um `web.config` gerado por slot.

### Ensaio no `Ratio-previa` antes da troca

- **Contexto:** um `web.config` quebrado só aparecia depois da troca: cerca de 7 s de erro 500 (64 de
  402 requisições no teste).
- **Alternativas:** trocar e testar depois.
- **Por quê:** o erro aparece antes de o usuário ver. 0 falhas no teste.
- **Consequências:** um site a mais, em `127.0.0.1:8090`, durante a instalação.

### Rollback automático na falha e `voltar-versao.bat` manual

- **Contexto:** precisa haver um caminho de volta seguro.
- **Alternativas:** só o rollback manual.
- **Por quê:** uma falha na instalação não pode derrubar o site.
- **Consequências:** o rollback volta a aplicação, **não o banco**.

### Migrations só acrescentam (expand → contract)

- **Contexto:** durante a troca e depois de um rollback, a versão anterior roda sobre o banco já
  migrado pela nova.
- **Alternativas:** não se aplica.
- **Por quê:** sem isso, o rollback quebra.
- **Consequências:** é uma regra para o time de backend: remover ou renomear coluna ou tabela só numa
  versão seguinte.

### O time especifica o banco e o cliente instala

- **Contexto:** o banco é do cliente.
- **Alternativas:** o instalador instalar o PostgreSQL, no rascunho de 21/10.
- **Por quê:** o banco é do cliente.
- **Consequências:** o instalador só valida. A especificação é PostgreSQL 16 ou mais novo, banco com
  ICU `pt-BR`, usuário dono, `unaccent` e `pg_trgm` (ver
  [Preparar o banco num servidor novo](#preparar-o-banco-num-servidor-novo)).

### O usuário da API é dono do banco

- **Contexto:** a API migra o banco ao subir e precisa de DDL.
- **Alternativas:** um usuário só com `SELECT`.
- **Por quê:** sem DDL, as migrations falham.
- **Consequências:** o `appsettings.Production.example.json` do Backend ainda diz `<read-only-user>`
  e precisa ser corrigido (ver [Para continuar](#para-continuar)).

### `web.config` gerado pelo instalador a partir de um modelo

- **Contexto:** a porta da API muda conforme o slot.
- **Alternativas:** usar o `web.config` do zip do frontend, com a porta 5000 fixa e só `api/`.
- **Por quê:** só assim o proxy acompanha o slot.
- **Consequências:** o `web.config` do frontend é sobrescrito na instalação.

### Configuração fora do pacote

- **Contexto:** trocar a versão não pode perder configuração.
- **Alternativas:** um `appsettings.Production.json` dentro da pasta da versão.
- **Por quê:** a pasta da versão é descartável.
- **Consequências:** a senha do banco fica no `Environment` dos serviços, que usuários locais
  conseguem ler. Aceito num servidor só de administradores.

### Edge 111 ou mais novo no servidor, instalado pelo pacote

- **Contexto:** o frontend usa Tailwind v4, e o Edge 86 da ISO do Windows Server 2022 mostra a página
  sem estilo.
- **Alternativas:** não exigir.
- **Por quê:** o servidor também abre o sistema.
- **Consequências:** um MSI de cerca de 205 MB no pacote. As estações continuam como requisito do
  cliente.

### Conferência do `.sha256` no envio e na instalação

- **Contexto:** um arquivo pode se corromper na cópia.
- **Alternativas:** conferir só no envio.
- **Por quê:** o servidor não confia no caminho.
- **Consequências:** o envio falha com `ERRO` se o hash não bater, e a instalação também confere.

### VM de homologação no VirtualBox, com BIOS (DVP-09)

- **Contexto:** simular o cliente: Windows Server 2022, IIS e PostgreSQL 16.
- **Alternativas:** Hyper-V direto; UEFI.
- **Por quê:** o UEFI trava quando o VirtualBox roda sobre o Hyper-V.
- **Consequências:** snapshot só com a VM desligada.

## Como fazer

Do servidor vazio ao Ratio no ar, a ordem é:

1. [Preparar o banco num servidor novo](#preparar-o-banco-num-servidor-novo) (DBA do cliente).
2. [Montar a pasta de releases](#montar-a-pasta-de-releases) (time, na máquina secundária).
3. [Enviar para o servidor](#enviar-para-o-servidor) (time, na máquina secundária).
4. [Instalar pela primeira vez ou atualizar a versão](#instalar-pela-primeira-vez-ou-atualizar-a-versão)
   (TI do cliente).
5. [Carregar uma carga nova do `dw`](#carregar-uma-carga-nova-do-dw) (o time leva o zip, a TI do
   cliente carrega).
6. [Instalar o monitoramento depois do primeiro deploy](#instalar-o-monitoramento-depois-do-primeiro-deploy)
   (o time baixa os artefatos, a TI do cliente instala).

O que o cliente precisa ter:

- **Servidor:** Windows Server 2019 ou mais novo, com as atualizações cumulativas em dia, 5 GB livres em `C:`, uma conta de administrador
  local para a TI, a porta 80 liberada para as estações, a porta 445 (SMB) liberada para a máquina
  secundária e acesso ao PostgreSQL. CPU e memória mínimas ainda não estão definidas (ver
  [Para continuar](#para-continuar)).
- **Máquina secundária:** na rede do cliente, com internet, com o `gh` e com acesso de escrita à
  pasta `ratio-entrada` do servidor.

### Preparar o banco num servidor novo

**Quando:** antes da primeira instalação.

**Antes de começar:** PostgreSQL 16 ou mais novo e um superusuário.

1. Crie o usuário da API. A senha não pode ter aspas nem ponto e vírgula:
   ```sql
   CREATE ROLE ratio_api LOGIN PASSWORD '<senha>';
   ```
2. Crie o banco:
   ```sql
   CREATE DATABASE ratio OWNER ratio_api TEMPLATE template0 ENCODING 'UTF8'
     LOCALE_PROVIDER icu ICU_LOCALE 'pt-BR' LOCALE 'pt-BR';
   ```
3. Conecte no banco e crie as extensões:
   ```sql
   \c ratio
   CREATE EXTENSION IF NOT EXISTS unaccent;
   CREATE EXTENSION IF NOT EXISTS pg_trgm;
   ```
4. Libere o acesso ao banco a partir do servidor do Ratio.

**Como conferir:** na instalação, a etapa 4 mostra `OK PostgreSQL 16, extensoes unaccent e pg_trgm,
usuario ... com permissao de criar tabelas`.

**Como desfazer:** `DROP DATABASE ratio;` e `DROP ROLE ratio_api;`.

### Montar a pasta de releases

**Quando:** a cada versão.

**Antes de começar:** na máquina secundária, o `gh` autenticado (os repositórios são públicos) e os
MSIs de pré-requisito baixados dos links oficiais (ver [Referências](#referências)). Cada repositório
tem a sua tag. A regra é levar a release mais nova da API com a release mais nova do web, no momento
de montar o pacote. Os pacotes usados na VM foram:

| Pacote | API | Web |
| --- | --- | --- |
| `v2.6.0` | `v2.6.0` | `v2.4.0` |
| `v3.0.0` | `v3.0.0` | `v3.0.0` |

1. Baixe a API. A pasta do pacote leva o nome da tag da API:
   ```
   gh release download <tag-api> -R Concord-API/API5-Backend -p "ratio-api-*" -D ratio-releases\<tag-api>
   ```
2. Baixe o web para a mesma pasta:
   ```
   gh release download <tag-web> -R Concord-API/API5-Frontend -p "ratio-web-*" -D ratio-releases\<tag-api>
   ```
3. Baixe os scripts da `main` do Backend:
   ```
   gh repo clone Concord-API/API5-Backend API5-Backend -- --depth 1
   ```
4. Copie os scripts da pasta `API5-Backend\deploy\` para `ratio-releases\`: `enviar-ratio.bat` e
   `enviar-ratio.ps1` na raiz; `instalar-ratio.*`, `voltar-versao.*`, `ratio-comum.ps1` e
   `web.config` em `instalador\`. O `README.md` da pasta não vai para o servidor.
5. Ponha os MSIs em `pre-requisitos\`.

**Como conferir:** no envio, a etapa 1 mostra `OK versao a enviar: <tag-api>`.

**Como desfazer:** apague a pasta `<tag-api>`.

### Enviar para o servidor

**Quando:** depois de montar a pasta de releases.

**Antes de começar:** na máquina secundária, com a conta `ratio-envio`, que só precisa da permissão
**Alterar** no compartilhamento `ratio-entrada` e **modificar** em `C:\RatioEntrada`, sem nenhum
acesso administrativo. Se precisar de credencial:
```
net use \\<servidor>\ratio-entrada /user:<servidor ou domínio>\<usuário>
```

1. Rode o envio. O destino pode ser o compartilhamento ou uma pasta local; o 2º argumento,
   opcional, é a versão:
   ```
   enviar-ratio.bat \\<servidor>\ratio-entrada
   ```
   Saída esperada: as 4 etapas com `OK` e `Envio concluido: versao vX.Y.Z em ...`. Se der `ERRO`,
   o caminho do log aparece logo abaixo, em `%TEMP%`.

**Como conferir:** a pasta de entrada tem o instalador, a pasta da versão e os pré-requisitos.

**Como desfazer:** apague o conteúdo da pasta de entrada.

### Instalar pela primeira vez ou atualizar a versão

**Quando:** na primeira instalação e a cada versão nova.

**Antes de começar:** a TI do cliente, com uma conta de administrador do servidor; o banco
preparado; na primeira vez, os dados da conexão com o banco.

1. Abra `C:\RatioEntrada`.
2. Dê dois cliques em `instalar-ratio.bat` e aceite a elevação.
3. Na primeira vez, responda servidor, porta, banco, usuário e senha do banco.

Saída esperada: as 8 etapas e a faixa `RATIO vX.Y.Z NO AR` com as URLs. Depois,
`Versao anterior guardada: ... Para voltar a ela: C:\Ratio\voltar-versao.bat` e
`Log desta execucao: C:\ProgramData\Ratio\logs\instalacao-<data>.log`.

**Como conferir:** ver [Como saber se está funcionando](#como-saber-se-está-funcionando).

**Como desfazer:** [Voltar para a versão anterior](#voltar-para-a-versão-anterior).

### Carregar uma carga nova do `dw`

**Quando:** depois da primeira instalação e a cada release `load-*` nova.

**Antes de começar:**

- O time baixa a carga na máquina secundária. A TI do cliente carrega no servidor, com o `psql` 16
  e a senha do usuário do banco; não precisa de administrador do Windows.
- A carga precisa ser **da mesma versão de schema da API no ar**: a `load-20261025-V030` exige a
  migration `V030__keep_themes_with_every_search_term.sql`, que é a última da `v2.6.0`, da `v3.0.0`
  e da `main` do Backend.

1. Na máquina secundária, o time baixa a carga:
   ```
   gh release download load-20261025-V030 -R Concord-API/API5-Pipeline -p "ratio-load-*" -D carga
   ```
2. O time copia a pasta `carga` para a pasta de entrada do servidor. O `enviar-ratio.bat` não copia
   a carga: a cópia é à mão.
3. No servidor, a TI confere o hash. O resultado tem que ser igual ao 1º campo de
   `carga\ratio-load-20261025-V030.zip.sha256`:
   ```powershell
   (Get-FileHash carga\ratio-load-20261025-V030.zip -Algorithm SHA256).Hash.ToLower()
   ```
4. Extrai:
   ```powershell
   Expand-Archive carga\ratio-load-20261025-V030.zip -DestinationPath carga
   ```
5. Carrega:
   ```
   psql -h <servidor do banco> -U <usuário da API> -d <banco> -v ON_ERROR_STOP=1 -f carga\ratio-load.sql
   ```

O arquivo roda numa transação só: confere a versão de schema, faz `TRUNCATE` das tabelas do `dw`,
`COPY`, `setval` das sequências e `REFRESH MATERIALIZED VIEW` de 11 visões. Ele aborta com:

- `Versão de schema diferente: o arquivo de carga é da ... e o banco está na ...`, se o schema não
  bate;
- `O banco não foi migrado pela API: suba a API antes de carregar o arquivo.`, se a API ainda não
  subiu nesse banco.

**Como conferir:** o `/health/ready` passa de 503 `sem carga publicada` para 200
`{"status":"Pronto","lastExtractionAt":...}`.

**Como desfazer:** carregue a carga anterior. O arquivo faz `TRUNCATE` antes de carregar.

### Voltar para a versão anterior

**Quando:** a versão nova está no ar e tem problema.

**Antes de começar:** a TI do cliente, com uma conta de administrador do servidor; uma versão
`anterior` no `estado.json`.

1. Dê dois cliques em `C:\Ratio\voltar-versao.bat` e digite `S`. Ou, sem a pergunta:
   ```powershell
   C:\Ratio\voltar-versao.ps1 -Sim
   ```
   Saída esperada: as 4 etapas e `RATIO DE VOLTA NA VERSAO vX.Y.Z`.

**Como conferir:** o `estado.json` com os slots invertidos e os sinais de
[Como saber se está funcionando](#como-saber-se-está-funcionando).

**Como desfazer:** rode de novo; ele volta para a outra versão. O banco não volta.

### Recuperar a API que não sobe

**Quando:** o site responde, mas `/api/...` dá 502 ou o `/health/ready` dá 503.

**Antes de começar:** a TI do cliente, com uma conta de administrador do servidor.

1. Veja qual slot está ativo:
   ```powershell
   Get-Content C:\Ratio\estado.json
   ```
2. Veja os serviços:
   ```powershell
   Get-Service RatioApi-A, RatioApi-B
   ```
3. Leia o fim do log do slot ativo, `C:\ProgramData\Ratio\logs\ratio-<slot>-<data>.log`.
4. Se for o banco (`/health/ready` com `banco inacessível`), corrija a conexão:
   ```
   instalar-ratio.bat -ReconfigurarBanco -Reinstalar
   ```
5. Se for a versão, [volte para a anterior](#voltar-para-a-versão-anterior).
6. Para só subir o serviço na mão:
   ```powershell
   Start-Service RatioApi-<slot>
   ```

**Como conferir:** ver [Como saber se está funcionando](#como-saber-se-está-funcionando).

**Como desfazer:** não se aplica; nenhum passo muda a versão no ar, a não ser o voltar versão.

### Instalar o monitoramento depois do primeiro deploy

**Quando:** depois da primeira instalação. A [DVP-68](https://github.com/Concord-API/API-5/issues/380)
ainda está aberta: veja o que falta em [Para continuar](#para-continuar). O funcionamento dos scripts
é da frente de [Monitoramento](../monitoring/README.md).

**Antes de começar:** o time baixa os artefatos na máquina secundária. A TI do cliente instala no
servidor com uma conta de administrador, porque os scripts instalam serviços e MSIs. O PostgreSQL
precisa estar rodando como serviço no servidor.

1. Na máquina secundária, o time baixa os itens do `artifacts.json`:
   ```powershell
   .\Get-ObservabilityArtifacts.ps1 -Destination <pasta>
   ```
2. O time leva a pasta `observability` e os artefatos para a pasta de entrada do servidor.
3. No servidor, a TI instala. O script pede a senha do admin do Grafana na hora:
   ```powershell
   .\Install-Observability.ps1 -ArtifactsPath <pasta>
   ```
4. Liga o monitoramento do PostgreSQL. O script pede a senha do `postgres` na hora e exige o
   serviço `Alloy`:
   ```powershell
   .\Initialize-PostgresMonitoring.ps1 -PostgresBin <...\bin> -PostgresService <serviço do postgres>
   ```
5. Liga a telemetria da API. **Enquanto a DVP-68 não for concluída**, defina
   `OpenTelemetry__Endpoint=http://127.0.0.1:4317` nas variáveis (`Environment`) do `RatioApi-A` e
   do `RatioApi-B` e reinicie o serviço ativo. Esse valor se perde na troca seguinte, porque o
   instalador e o voltar versão regravam o `Environment` (ver
   [Configuração fora do pacote](#configuração-fora-do-pacote)); repita o passo depois de cada
   instalação e de cada voltar versão.

   Com a DVP-68, este passo deixa de existir: o `Install-Observability.ps1` grava o endereço em
   `HKLM\SOFTWARE\Ratio`, e o instalador o põe nos dois slots. Se o Ratio já estiver no ar quando o
   monitoramento for instalado, a telemetria liga na próxima instalação. Para ligar na hora, rode
   `instalar-ratio.bat -Reinstalar`, que troca de slot sem parar o site.

**Como conferir:**

- os serviços `ratio-prometheus`, `ratio-loki`, `ratio-tempo`, `Alloy` e `Grafana` rodando;
- o `Install-Observability.ps1` espera `127.0.0.1:9090/-/ready`, `:3100/ready`, `:3200/ready`,
  `:12345/-/ready` e `:3000/api/health`;
- os dashboards com dados da API e do PostgreSQL.

**Como desfazer:** é da frente de [Monitoramento](../monitoring/README.md).

## Como saber se está funcionando

- `http://<servidor>/` responde 200 com a tela, e `http://<servidor>/tema/1` também, o que prova que a
  regra `Ratio SPA` funciona.
- `http://<servidor>/health` responde 200 com o texto `Saudável`.
- `http://<servidor>/health/ready` responde:
  - 200 `{"status":"Pronto","lastExtractionAt":...}` quando está tudo certo;
  - 503 com `reason` `sem carga publicada` (falta carga) ou `banco inacessível`.
- `http://<servidor>/api/themes?q=dano` responde 200.
- `Get-Service RatioApi-A, RatioApi-B`: o slot de `ativo` no `estado.json` está `Running` e
  automático, e o outro está `Stopped`.
- `Get-Website Ratio`: `Started`, com `physicalPath` igual a `<pasta do ativo>\web`.
- Das estações, as portas 5001, 5002 e 5432 não respondem. A etapa 8 da instalação confere as da
  API (5001 e 5002) e mostra `a API so aceita conexoes do proprio servidor`; a 5432 é do banco do
  cliente e o instalador não confere.
- Logs: o `instalacao-*.log` termina em `NO AR`, e o `ratio-<slot>-*.log` não tem `ERR` novo.

**Teste de disponibilidade usado na validação:** `GET /` e `GET /api/themes?q=dano` a cada 200 ms,
de outra máquina, durante a instalação ou o voltar versão.

- 22 e 23/10/2026: 0 falhas em todas as trocas.
- 26/11/2026: `v2.6.0` → `v3.0.0` → voltar, 410 rodadas e 0 falhas.

## Problemas conhecidos

### No servidor

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| `502` em `/api/...` | o serviço do slot ativo está parado | veja o slot no `estado.json`, leia o `ratio-<slot>-*.log` e rode `Start-Service` |
| `404` ao recarregar `/tema/123` | falta o `web.config` no `web\` ativo ou o URL Rewrite não está instalado | rode o instalador com `-Reinstalar` |
| `/health/ready` 503 `sem carga publicada` | o `dw` está vazio | [carregue a carga](#carregar-uma-carga-nova-do-dw) |
| `/health/ready` 503 `banco inacessível` | o banco está parado ou a credencial está errada | `-ReconfigurarBanco` |
| Com o banco vazio, cada `/health/ready` grava `ERR` com stack trace ("theme_strength não foi preenchida") | comportamento da API sem carga | ignore até a carga; o ajuste é do backend |
| A API não sobe: "Your Windows doesn't fully support CET" | .NET 10 num Windows Server 2022 sem atualizações (visto na VM do monitoramento) | instale as atualizações cumulativas (funcionou com a build 20348.5622) |
| Página sem estilo (HTML puro) | navegador anterior ao 111, como o Edge 86 da ISO do Windows Server 2022 | Edge ou Chrome 111 ou mais novo; no servidor, o instalador instala o MSI |
| Serviço que não inicia (DLL corrompida) dava erro cru do `Start-Service` | — | já corrigido: mensagem clara e rollback do slot |
| Uma falha na versão nova deixava o slot guardado apontando para a versão quebrada | — | já corrigido: o instalador devolve o slot, e o `voltar-versao` sempre reaponta antes de ligar |
| Reinstalar a mesma versão da guardada sobrescrevia a pasta | — | já corrigido: pasta única `<versão>-<slot>-<data>` |
| `web.config` quebrado detectado só depois da troca (cerca de 7 s de 500) | — | já corrigido: ensaio no `Ratio-previa` |
| O Alloy sonda `http://127.0.0.1:5000/health` e `/health/ready` | o `config.alloy` assume a porta 5000, e nos slots a API está na 5001 ou na 5002 | ainda não corrigido (ver [Para continuar](#para-continuar)) |
| O monitoramento não mostra o estado dos serviços `RatioApi-A` e `RatioApi-B` | o filtro de serviços do `config.alloy` (`ratio-.*\|postgresql.*\|...`) não casa com `RatioApi-` | ainda não corrigido (ver [Para continuar](#para-continuar)) |
| A telemetria da API para de chegar depois de uma instalação ou de um voltar versão | o `Configurar-Servico` regrava o `Environment` sem o `OpenTelemetry__Endpoint` | defina de novo nos dois serviços; a correção está na DVP-68 |
| O zip da API traz um `web.config` que não é usado | gerado pelo `dotnet publish` | ignore |
| As respostas da API saem com `X-Powered-By: ARR/3.0` | o ARR acrescenta o cabeçalho | ainda não corrigido |

### Na VM de homologação

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| A VM trava no boot com UEFI (`DXE_AP`) | VirtualBox sobre o Hyper-V (Docker ou WSL ligado) | use firmware BIOS |
| Snapshot com a VM ligada derruba a VM (Guru Meditation) | VirtualBox sobre o Hyper-V | tire snapshot só com a VM desligada |
| A VM às vezes trava ou fica "unresponsive" | VirtualBox sobre o Hyper-V | desligue e ligue |
| A instalação desassistida falha com "cannot find the Microsoft Software License Terms" | `<ProductKey>` vazio na ISO de avaliação | use o arquivo de resposta sem esse bloco |
| `initdb` sem permissão na pasta de dados | o `initdb` descarta os privilégios de administrador | dê a permissão antes; só na VM, porque no cliente o banco é dele |
| O Edge 86 não atualiza pelo `MicrosoftEdgeUpdate` | ele roda fora da sessão do usuário | instale o MSI oficial com `msiexec /i ... /qn` |
| A rede em bridge na placa Wi-Fi não deu um IP alcançável à VM | VirtualBox com Wi-Fi | rede host-only com IP fixo (feito em 26/11/2026) |
| A carga completa `load-20261025-V030` não terminou em 26/11/2026: depois de cerca de 50 min, a sessão do `VBoxManage guestcontrol` que rodava o `psql` caiu e o banco ficou vazio (a transação voltou) | a queda da sessão remota. Não ficou provado que os 2 vCPU e 6 GB da VM sejam pouco. O `ratio-load.sql` tem 2,5 GB e a `fact_case_event`, 8.130.570 linhas | rode a carga com o `psql` direto na VM, não por sessão remota (ver [Para continuar](#para-continuar)) |

## Para continuar

**Pela metade:**

- **[DVP-68](https://github.com/Concord-API/API-5/issues/380) aberta.** Já feito: os scripts de
  observabilidade existem e o Grafana responde em `127.0.0.1:3000/monitoramento/`
  ([API5-Backend#183](https://github.com/Concord-API/API5-Backend/pull/183)). Falta, num PR só no
  API5-Backend, feito por `IsaacOliveiraSouza` e revisado por `thiagosabreu`:
  1. no deploy, o `Configurar-Servico`
     ([`ratio-comum.ps1`](https://github.com/Concord-API/API5-Backend/blob/main/deploy/ratio-comum.ps1))
     incluir o `OpenTelemetry__Endpoint` nos dois slots quando o valor existir em
     `HKLM\SOFTWARE\Ratio`. Hoje o valor posto à mão se perde na troca seguinte;
  2. no deploy, a etapa 5 do `instalar-ratio.ps1` criar, quando faltar, a regra `/monitoramento/` →
     `http://127.0.0.1:3000/monitoramento{R:1}` em `globalRules` do IIS e instalar a feature
     `Web-WebSockets`, que o Grafana Live usa (ver
     [Configurar o IIS para o Grafana](../monitoring/README.md#configurar-o-iis-para-o-grafana));
  3. na observabilidade, o `Install-Observability.ps1` gravar o endereço no registro (a chave
     `HKLM\SOFTWARE\Ratio` é só de administradores, e o script já roda com o administrador da TI),
     tirar a mensagem que pede a variável à mão e limpar os logs do IIS com mais de 15 dias, o mesmo
     prazo do Loki e do Tempo;
  4. na observabilidade, o `config.alloy` sondar `http://127.0.0.1/health` e `/health/ready` (a
     porta 80 aponta sempre para o slot ativo) e incluir `RatioApi-.*` no filtro de serviços;
  5. o link do `deploy/README.md` para esta doc e o `<read-only-user>` do
     `appsettings.Production.example.json`, que deve ser o dono do banco;
  6. conferir na VM a partir da pasta `deploy/` do repositório: instalar, voltar versão e o teste de
     disponibilidade com 0 falhas; os serviços e os dashboards com dados; o Grafana em
     `/monitoramento/`; a telemetria continuando depois da instalação e do voltar versão. Esse teste
     também cumpre o Verifies da [DVP-88](https://github.com/Concord-API/API-5/issues/449): os
     scripts do repositório são os testados na VM, e o único commit depois deles,
     [`071228e`](https://github.com/Concord-API/API5-Backend/commit/071228e625633dc1cbb00a351a0ae3a1b7b60320),
     só troca duas mensagens, mas ninguém instalou ainda a partir da pasta `deploy/`.
- **Rodar sem administrador.** Hoje os scripts exigem administrador local. O que falta está em
  [Rodar sem administrador](#rodar-sem-administrador).
- **A carga do `dw` é manual** e fica fora do instalador. Nenhuma carga completa foi levada até o
  fim: falta rodar uma na VM, com o `psql` direto, e medir o tempo e o uso da máquina.
- **[DVP-13](https://github.com/Concord-API/API-5/issues/182) sem registro.** A issue foi fechada por
  `victorgsnogueira`, mas não há registro de onde foi feito o ensaio "banco vazio → API migra →
  `psql -f` → `/health/ready` pronto", nem com qual carga.
- **Tasks fechadas com um escopo diferente do texto:**
  - a DVP-10 e a DVP-11 falam em disparo por release e secrets; o entregue são os dois `.bat` (ver
    [Decisões](#entrega-por-dois-bat-disparados-por-pessoas-dvp-10));
  - a DVP-09 pede acesso do time à VM pelo Tailscale e o runtime do .NET 10. O Tailscale não foi
    usado: a VM é acessada localmente, pela rede do VirtualBox. O runtime não é necessário, porque o
    `release.yml` do Backend publica a API com `--self-contained true` para `win-x64`, com o
    runtime dentro do zip. O critério usado para fechar foi a VM com Windows Server 2022, IIS e
    PostgreSQL 16 funcionando, que é o que a aplicação precisa no servidor.

**Limitações aceitas:**

- HTTP na porta 80, sem certificado: o certificado é interno do cliente.
- O rollback não volta o banco.
- A espera de 10 s antes de desligar a versão antiga corta requisições mais longas que isso.
- A senha do banco fica no `Environment` dos serviços.
- O MSI do Edge envelhece no pacote.

**Melhorias sugeridas:**

- A CI montar o pacote da versão (scripts, zips e `.sha256`) como artefato.
- O `enviar-ratio.bat` levar o zip da carga, e o instalador carregá-la com `psql` quando houver um
  `ratio-load-*.zip` na pasta.
- Rollback automático pelo monitoramento: o `voltar-versao.ps1 -Sim` já sai com 0 ou 1, falta a
  regra de quando chamar.
- Tirar o `web.config` do zip do frontend, ou fazer dele o modelo, porque hoje ele é sobrescrito.

**Ainda não definido:**

- A CPU e a memória mínimas do servidor do cliente. O instalador só confere o Windows Server 2019 ou
  mais novo e 5 GB livres em `C:`. A proposta, ainda sem medição, é 4 vCPU e 16 GB, com o
  PostgreSQL na mesma máquina; só se confirma com uma carga completa levada até o fim.

**Acessos para quem assumir:**

- Os arquivos da VM `ratio-ws` ou o pacote `demo-ratio.7z`, com o `senhas-da-vm.txt`.
- Leitura das releases dos três repositórios de código (são públicos) e o `gh`.
- A máquina secundária, na rede do cliente, com a conta `ratio-envio`.
- Nenhum acesso ao servidor do cliente: lá, quem roda tudo é a TI dele.

### Rodar sem administrador

Levantamento feito lendo o código; **não foi testado** com uma conta sem administrador.

Hoje o `instalar-ratio.bat` e o `voltar-versao.bat` pedem elevação (`Start-Process ... -Verb RunAs`),
e o `ratio-comum.ps1` para com `execute como administrador` se a conta não for administradora. O
objetivo é que a TI do cliente use a conta de administrador só na **preparação única** e no
monitoramento, e faça as **atualizações e o voltar versão** com a conta `ratio-operador`, de acesso
limitado (ver [Quem roda o quê](#quem-roda-o-quê)).

**Preparação única, só com administrador:**

| Operação | Onde no script | Por que precisa de administrador |
| --- | --- | --- |
| Instalar as features do IIS | `Install-WindowsFeature` (etapa 5) | instalar recurso do Windows |
| Instalar URL Rewrite, ARR e Edge | `Instalar-Msi`, com `msiexec /i ... /qn` (etapas 2 e 5) | MSI instalado por máquina |
| Ligar o proxy do ARR, criar o pool e o site `Ratio` e parar o `Default Web Site` | `appcmd set config ... /commit:apphost`, `New-WebAppPool`, `New-Website` e `Set-ItemProperty "IIS:\Sites\Default Web Site"` | grava o `applicationHost.config` |
| Liberar a porta 80 | `Enable-NetFirewallRule -Name IIS-WebServerRole-HTTP-In-TCP` | regra de firewall |
| Criar os serviços `RatioApi-A` e `RatioApi-B` | `sc.exe create`, `sc.exe failure` e `sc.exe description` (`Configurar-Servico`) | criar serviço no Windows |
| Criar `HKLM\SOFTWARE\Ratio` e gravar `ConexaoBanco` com acesso restrito | `Salvar-Conexao` (`Set-ItemProperty`, `Set-Acl`) | escrita em `HKLM` |
| Criar `C:\Ratio`, `C:\Ratio\versoes` e `C:\ProgramData\Ratio\logs` | `Iniciar-Log` | escrita na raiz do `C:` e em `ProgramData` |
| Dar à conta `ratio-operador` os acessos da tabela seguinte | — | alterar permissão de serviço, registro e pastas |

**O que a conta `ratio-operador` precisa a cada atualização e voltar versão:**

| Operação | Acesso mínimo | Como conceder (administrador, uma vez) |
| --- | --- | --- |
| Entrar no servidor | logon local ou RDP | grupo `Remote Desktop Users`, se for por RDP |
| Ler a pasta de entrada (etapa 3) | leitura em `C:\RatioEntrada` | `icacls C:\RatioEntrada /grant "ratio-operador:(OI)(CI)RX"` |
| Criar a pasta da versão, extrair, gerar o `web.config`, apagar versão antiga, gravar o `estado.json` e copiar o `voltar-versao.*` e o `ratio-comum.ps1` (etapas 6 e 7) | modificar em `C:\Ratio` | `icacls C:\Ratio /grant "ratio-operador:(OI)(CI)M"` |
| Gravar o log (`Start-Transcript`) | modificar em `C:\ProgramData\Ratio\logs` | `icacls C:\ProgramData\Ratio\logs /grant "ratio-operador:(OI)(CI)M"` |
| Dar leitura da pasta nova ao serviço (`icacls ... "NT SERVICE\<serviço>:(OI)(CI)RX"`) | alterar permissão, que o "modificar" não inclui | evitar: dar uma vez, com herança, `RX` aos dois serviços em `C:\Ratio\versoes` e `M` em `C:\ProgramData\Ratio\logs`, e tirar esse `icacls` do script |
| Ler a conexão com o banco (`Ler-Conexao`) | leitura em `HKLM\SOFTWARE\Ratio` | regedit → Permissões → `ratio-operador`: Leitura. Gravar (`-ReconfigurarBanco`) continua só com o administrador |
| Gravar a conexão (`Salvar-Conexao`, com `Set-Acl`), que a etapa 7 faz **em toda instalação** | alterar permissão da chave, que só o administrador tem | o script só deve gravar quando a conexão mudar |
| Apontar o serviço para a pasta nova, mudar o início, subir e parar (`sc.exe config`, `Start-Service`, `Stop-Service`) | consultar, iniciar, parar e alterar a configuração do `RatioApi-A` e do `RatioApi-B` | partir do `sc.exe sdshow RatioApi-A` e rodar `sc.exe sdset RatioApi-A "<SDDL atual + (A;;CCLCSWRPWPDTLOCRRCDC;;;<SID da ratio-operador>)>"`; o mesmo no `RatioApi-B`. O `sdset` substitui o descritor inteiro |
| Gravar as variáveis do serviço (`Environment`) | definir e consultar valor em `HKLM\SYSTEM\CurrentControlSet\Services\RatioApi-A` e `-B` | regedit → Permissões → `ratio-operador`: Definir valor e Consultar valor |
| Trocar a pasta do site e criar e apagar o `Ratio-previa` (`Set-ItemProperty`, `New-Website`, `Remove-Website`) | escrita no `applicationHost.config`, que na prática é administrador | mudar o desenho (abaixo) |
| Ligar o proxy, parar o `Default Web Site` e liberar o firewall (a etapa 5 faz isso **em toda execução**) | administrador | o script só deve fazer isso quando faltar, na primeira instalação |
| Instalar o Edge (etapa 2) | administrador | com a preparação feita, não roda |
| Conferir as portas da API (`Get-NetTCPConnection`) e o banco com `psql` | nenhum acesso a mais | — |

**Mudança de desenho para não escrever no IIS** (proposta, não implementada):

- o site `Ratio` aponta fixo para `C:\Ratio\atual\web`;
- o `Ratio-previa` é criado uma vez, em `127.0.0.1:8090`, apontando para `C:\Ratio\previa\web`;
- `atual` e `previa` são junções de pasta (`mklink /J`), que uma conta comum cria e troca com
  "modificar" em `C:\Ratio`;
- trocar de versão vira trocar a junção, sem mexer na configuração do IIS.

**O que falta no script:**

1. exigir administrador só na primeira instalação, e não na atualização nem no voltar versão;
2. rodar a etapa 5, o `Default Web Site` e o firewall só quando faltar algo, e o `Salvar-Conexao`
   só quando a conexão mudar;
3. trocar os `icacls` por permissão herdada;
4. trocar o `physicalPath` e o `New-Website` pelas junções;
5. um script que conceda os acessos da tabela acima;
6. testar com uma conta sem administrador, incluindo se o `Get-Website` funciona sem administrador
   (pode precisar de leitura em `%windir%\System32\inetsrv\config`) e se a SDDL proposta basta.

## Referências

**Tasks e PRs:**

| Task | Feita por | PRs |
| --- | --- | --- |
| [DVP-09](https://github.com/Concord-API/API-5/issues/256) Create and configure the test virtual machine with every dependency the application needs | `IsaacOliveiraSouza` | sem PR: a VM fica fora de repositório |
| [DVP-10](https://github.com/Concord-API/API-5/issues/255) Deploy every release to the test virtual machine automatically | `IsaacOliveiraSouza` | sem PR na época: os scripts entraram no repositório depois, na DVP-88 |
| [DVP-11](https://github.com/Concord-API/API-5/issues/257) Document the automated deploy | `IsaacOliveiraSouza` | sem PR: o guia ficou fora de repositório, e esta doc é a versão oficial |
| [DVP-13](https://github.com/Concord-API/API-5/issues/182) Run the API on the homologation server so it creates the schema and the team loads the data file | `IsaacOliveiraSouza` e `victorgsnogueira` | sem PR |
| [DVP-68](https://github.com/Concord-API/API-5/issues/380) Install the monitoring on the server after the first deploy | `IsaacOliveiraSouza` | aberta |
| [DVP-88](https://github.com/Concord-API/API-5/issues/449) Version the deploy scripts in the API5-Backend repository | `IsaacOliveiraSouza` | [API5-Backend#209](https://github.com/Concord-API/API5-Backend/pull/209) e [API5-Backend#210](https://github.com/Concord-API/API5-Backend/pull/210) |

**PRs de outras frentes que o deploy usa:**

- [API5-Frontend#58](https://github.com/Concord-API/API5-Frontend/pull/58): o `web.config` do IIS
  no frontend.
- [API5-Backend#123](https://github.com/Concord-API/API5-Backend/pull/123): o script de instalação
  da observabilidade.
- [API5-Backend#147](https://github.com/Concord-API/API5-Backend/pull/147): os logs da API fora do
  Event Log, com a API como serviço Windows.
- [API5-Backend#183](https://github.com/Concord-API/API5-Backend/pull/183): o Grafana em
  `/monitoramento/`.

**Ferramentas e versões:**

- Windows Server 2022 Standard Evaluation (Desktop Experience) e IIS 10.
- [URL Rewrite 2.1](https://learn.microsoft.com/iis/extensions/url-rewrite-module/) —
  [MSI](https://download.microsoft.com/download/1/2/8/128E2E22-C1B9-44A4-BE2A-5859ED1D4592/rewrite_amd64_en-US.msi).
- [Application Request Routing 3.0](https://learn.microsoft.com/iis/extensions/planning-for-arr/) —
  [MSI](https://download.microsoft.com/download/E/9/8/E9849D6A-020E-47E4-9FD0-A023E99B54EB/requestRouter_amd64.msi).
- Microsoft Edge Enterprise 155 — [MSI](https://go.microsoft.com/fwlink/?LinkID=2093437).
- [PostgreSQL 16](https://www.postgresql.org/docs/16/) (16.14 na VM).
- .NET SDK 10.0.401 (`global.json` do Backend), publicado self-contained `win-x64`;
  [ASP.NET Core como serviço Windows](https://learn.microsoft.com/aspnet/core/host-and-deploy/windows-service).
- [`sc.exe config`](https://learn.microsoft.com/windows-server/administration/windows-commands/sc-config).
- VirtualBox 7.2.22.
- Observabilidade (`artifacts.json`): Prometheus 3.15.0, Loki 3.7.8, Tempo 3.1.1, Alloy 1.20.1,
  Grafana 13.2.3 e WinSW 2.12.0.

**Docs das outras frentes:** [CI](../ci/README.md), onde estão a
[release do Backend e do Frontend](../ci/README.md#release-do-backend-e-do-frontend) e a
[release da carga](../ci/README.md#release-da-carga-pipeline); [Monitoramento](../monitoring/README.md),
dona dos scripts de observabilidade.
