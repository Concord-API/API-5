# Manual do Ratio

Veja a versão em inglês [aqui](../../Manual/README.md).

| | |
| --- | --- |
| Escrito por | Vinicius - PO |
| Atualizado em | 10/12/2026 |
| Versão em PDF | [manual-do-ratio.pdf](manual-do-ratio.pdf) |

## 1. Apresentação

Este manual descreve o Ratio por inteiro: o que o sistema faz, as partes que o compõem, como os dados chegam até a tela, como instalar versões e cargas de dados, como monitorar, como proteger e como evoluir o código. Ele corresponde à versão de dezembro de 2026, conferida na `main` dos repositórios API-5, API5-Backend, API5-Frontend e API5-Pipeline.

### Organização do manual

| Seção | Conteúdo |
| --- | --- |
| 2. Visão geral | O que o Ratio faz, as regras do produto e o que ele não faz |
| 3. Arquitetura | As partes do sistema, onde cada uma roda e as decisões de projeto |
| 4. Repositórios | Onde está o código, como as mudanças entram e como as versões são numeradas |
| 5 a 7. Pipeline, Backend e Frontend | Como cada parte funciona por dentro |
| 8. Implantação | Requisitos do servidor, instalação, troca e volta de versão, carga de dados e monitoramento |
| 9. Segurança | Controles existentes, credenciais e dados processuais |
| 10. Operação | Sinais de saúde, painéis, logs, backup e capacidade |
| 11. Manutenção | Ambiente local, CI, regras de evolução e trabalho em aberto |
| 12. Solução de problemas | Sintoma, causa e o que fazer |
| 13. Glossário | Termos do domínio e documentação de referência |

### Atividades de operação

| Atividade | Onde acontece | Como |
| --- | --- | --- |
| Instalar e trocar versões | Servidor de produção | Scripts PowerShell que conferem, ensaiam e desfazem sozinhos |
| Aplicar a carga de dados | Banco de produção | Um arquivo SQL aplicado com `psql`, numa transação só |
| Acompanhar a saúde do sistema | Servidor de produção | Grafana local; nenhum dado de monitoramento sai do servidor |
| Coletar dados e gerar cargas | Fora do servidor de produção | Pipeline em Python, com internet e a chave do DataJud |
| Desenvolver e publicar versões | GitHub, organização Concord-API | Pull requests, CI e releases |

### Convenções deste manual

- Nomes de arquivo, comando, serviço, variável e endpoint aparecem em `fonte de código`, iguais ao código.
- Nenhuma senha, token ou chave aparece aqui: só o nome e onde fica configurado.
- A documentação técnica completa mora no repositório API-5, em `Documentation/pt_br`. Este manual é a porta de entrada e aponta para ela quando o detalhe é longo.

## 2. Visão geral do Ratio

O Ratio responde a uma pergunta de advogados e juízes: como os tribunais estão decidindo sobre este tema? A pessoa descreve o caso com as próprias palavras e recebe os temas jurídicos relacionados, ordenados pela força do entendimento, com a procedência de cada número. O nome vem de *ratio decidendi*, o fundamento que se repete e vira padrão nas decisões.

### Regras do produto

Três regras atravessam todo o sistema. Qualquer mudança futura precisa mantê-las, porque o usuário cita o que lê no Ratio.

1. **Todo número é rastreável.** Cada número mostra a fonte, a data de extração e o `n` de processos de onde saiu. Nenhum número é gerado por IA generativa.
2. **O que não existe é explicado.** Quando falta dado, a tela diz o que falta e por quê, em vez de mostrar campo vazio ou valor plausível.
3. **Só matéria cível, de cinco tribunais:** TJSP, TJRJ, TJMG, STJ e STF. Processo penal não entra na base, porque nele uma "procedência" é uma condenação e o percentual favorável se inverteria.

### O que o usuário faz

| Funcionalidade | O que aparece na tela |
| --- | --- |
| Busca em linguagem natural | Temas jurídicos curados, não uma lista de processos, ordenados pelo score de força |
| Filtros | Tribunal, período, instância e força mínima, com a contagem de processos por tribunal |
| Score de força | Nota de 0 a 100 com o grau Consolidada, Dominante, Em formação ou Divergente (graduado a partir de 10 julgados) |
| Entendimento em prosa | Frase que abre com o número que responde à pergunta, sempre com o `n` ao lado do percentual |
| Distribuição dos resultados | Figura com procedente, parcialmente procedente e improcedente, com a fonte |
| Evolução anual e por tribunal | Alinhamento ano a ano com frase de tendência, por tribunal e por câmara, com sinal de câmara divergente |
| Base auditável | Amostra de processos, acórdãos com ementa, precedentes qualificados (temas repetitivos do STJ) e doutrina relacionada |
| Dados do processo | Os dados de cada processo da amostra, exibidos dentro do Ratio |
| Temas que mudaram | Temas cuja taxa de procedência mudou entre 2021–2024 e 2025–2026, e o antes e depois do tema repetitivo do STJ. Ainda em desenvolvimento: não está na versão atual da `main` |
| Exportação e citação | CSV das decisões do tema e citação pronta, com fonte, data, escopo e `n` |

### O que o Ratio não faz

- Não tem login, cadastro nem tela que grava dados. Todas as rotas da API são de leitura (`GET`).
- Não consulta a internet enquanto atende o usuário. Os dados chegam por um arquivo de carga, aplicado no banco de produção.
- Não atualiza dados sozinho. A base fica na data da última carga aplicada, e essa data aparece em toda tela com números.
- Não cobre matéria penal nem tribunais fora dos cinco listados.

## 3. Arquitetura

O Ratio tem duas metades que não se conectam diretamente. Fora do servidor de produção, o Pipeline coleta e prepara os dados e publica um arquivo de carga. No servidor de produção, o IIS, a API e o PostgreSQL só atendem consultas. O que liga as duas metades são arquivos: releases da API e do site e a carga de dados, copiados para a pasta `ratio-entrada` do servidor.

```mermaid
flowchart TD
    subgraph EQUIPE["Preparação dos dados e publicação · fora do servidor de produção"]
        direction LR
        F["Fontes públicas<br/>DataJud, STJ, e-SAJ do TJSP<br/>DOAJ, SciELO, OAI-PMH"] --> P["Pipeline · Python 3.12<br/>coleta, monta o dw e<br/>gera o arquivo de carga"]
        P --> GH["GitHub Releases<br/>zips da API e do site<br/>e a carga load-AAAAMMDD-V0NN"]
    end

    U(["Usuário na intranet"])

    subgraph SERVIDOR["Servidor de produção · Windows Server · intranet"]
        direction LR
        IIS["IIS · porta 80<br/>site React (estático)<br/>repassa /api e /health<br/>Grafana em /monitoramento/"] --> API["API .NET 10<br/>RatioApi-A :5001<br/>RatioApi-B :5002<br/>só 127.0.0.1, só leitura"]
        API --> DB[("PostgreSQL 16<br/>dw: fato, dimensões, views<br/>migrations.schema_versions<br/>recebe a carga via psql")]
        API -->|"telemetria"| MON["Monitoramento<br/>Alloy → Prometheus, Loki, Tempo → Grafana<br/>nada sai do servidor"]
    end

    GH -->|"arquivos copiados para ratio-entrada:<br/>instalação das versões e da carga"| SERVIDOR
    U --> IIS
```

*Arquitetura do Ratio: lado da equipe e servidor do cliente.*

O navegador fala só com o IIS; a API e o monitoramento escutam apenas em `127.0.0.1`, e nada no servidor depende de internet para funcionar.

### Componentes

| Componente | Onde roda | O que faz |
| --- | --- | --- |
| Site | IIS do servidor de produção | Páginas React, só arquivos estáticos; chama a API em `/api` no mesmo endereço |
| IIS | Servidor de produção, porta 80 | Serve o site, repassa `/api/*` e `/health*` para a API (URL Rewrite e ARR) e publica o Grafana em `/monitoramento/` |
| API | Servidor de produção, dois serviços do Windows | Responde às consultas lendo o `dw` e aplica as migrations ao subir. Dois slots (`RatioApi-A` e `RatioApi-B`) permitem trocar de versão sem parar |
| Banco | PostgreSQL 16 de produção | Guarda o `dw` (modelo dimensional) e o journal de migrations |
| Monitoramento | Servidor de produção | Alloy coleta; Prometheus (métricas), Loki (logs) e Tempo (traces) guardam; Grafana mostra |
| Pipeline | Máquina de quem gera a carga | Coleta, transforma, valida e exporta o arquivo de carga |
| Banco de carga | PostgreSQL 16 de trabalho, fora da produção | Banco de trabalho do Pipeline (`raw`, `staging`, `etl`, `dw`); só o `dw` segue para a produção |
| GitHub | Nuvem | Código, CI (GitHub Actions) e releases |

### O caminho de uma consulta

1. O usuário busca, por exemplo, "plano de saúde negou cirurgia". O site chama `GET /api/themes?q=...`.
2. O IIS repassa a chamada para o slot ativo da API, em `127.0.0.1`.
3. A API chama a função `dw.search_themes` no banco, que busca em português, sem acento e com sinônimos, e ordena pela força do entendimento.
4. A API acrescenta o escopo declarado e devolve JSON.
5. O site confere o formato com um schema `zod` e desenha a lista.

### Decisões de arquitetura

| Decisão | Consequência na operação |
| --- | --- |
| Instalação local em Windows Server, sem nuvem | Toda versão chega como arquivo e é instalada por scripts executados no servidor |
| Dados preparados fora do servidor e entregues como arquivo de carga | O servidor não tem Python nem acesso às fontes. Atualizar dados é aplicar uma carga completa; não existe atualização parcial |
| A API é dona da estrutura do banco | Só as migrations da API mudam o `dw`. A carga recusa um banco de outra versão de schema |
| Cálculos prontos no banco (views materializadas) | Consultas rápidas; mudar um cálculo exige migration e carga novas |
| PostgreSQL 16 com `unaccent`, `pg_trgm` e ICU `pt-BR` | O banco de produção precisa dessas extensões, criadas por um superusuário |
| API só de leitura, atrás do IIS | Sem login e sem dado de usuário. Gravar dados no futuro exige rever segurança e banco |
| Troca de versão blue-green | Voltar uma versão é apontar de novo para o slot anterior |
| Monitoramento local com OpenTelemetry | Nenhum dado de monitoramento sai do servidor |
| Nenhum número vem de IA generativa | Toda frase e todo número podem ser conferidos no banco |

## 4. Repositórios e organização do código

O Ratio vive em quatro repositórios da organização [Concord-API](https://github.com/Concord-API) no GitHub. Cada um tem a própria numeração de versão, o próprio CI e as próprias releases.

| Repositório | Conteúdo | Tecnologia | O que publica |
| --- | --- | --- | --- |
| [API-5](https://github.com/Concord-API/API-5) | Documentação oficial (requisitos, arquitetura, ETL, DevOps), em inglês e em `Documentation/pt_br`. Inclui os outros três como submódulos e o Radar de QA | Markdown | Nada |
| [API5-Backend](https://github.com/Concord-API/API5-Backend) | A API, as migrations do banco, os scripts de instalação (`deploy/`), a stack de monitoramento (`observability/`) e a carga de amostra com o teste de carga (`acceptance/`) | .NET 10, C#, Dapper, DbUp | `ratio-api-<tag>-win-x64.zip` e o hash |
| [API5-Frontend](https://github.com/Concord-API/API5-Frontend) | O site, em `ratio/` (monorepo com `apps/web` e `packages/ui`) | React 19, TypeScript, Vite | `ratio-web-<tag>.zip` e o hash |
| [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) | A coleta, a transformação e a exportação do arquivo de carga | Python 3.12 | `ratio-load-AAAAMMDD-V0NN.zip`, com o SQL, o hash e o manifesto |

### Branches e entrada de mudanças

- `main` é a branch estável e protegida. Ninguém faz push direto nela nem nas branches `usX`.
- Cada funcionalidade tem uma branch base `usX` (por exemplo `us21`).
- Cada parte do trabalho tem uma branch `<id>-<Titulo-Com-Hifens>`, criada a partir da `usX` e integrada nela por pull request.
- A `usX` entra na `main` por pull request, com o CI verde e a aprovação do time `code-reviewers`.
- Commits em inglês, só com a linha de assunto, nos tipos `feat`, `fix`, `refactor`, `docs`, `test` e `chore`.

### Versionamento das releases

Todo pull request para a `main` do Backend e do Frontend leva exatamente um rótulo `release:*`, que decide a versão `vX.Y.Z` publicada quando o CI da `main` passa.

| Rótulo | Quando usar | Efeito |
| --- | --- | --- |
| `release:sprint` | Último pull request de um ciclo de entregas | Sobe X e zera Y e Z (`v1.2.1` → `v2.0.0`) |
| `release:us` | Funcionalidade concluída | Sobe Y e zera Z (`v1.2.1` → `v1.3.0`) |
| `release:fix` | Correção direto na `main` | Sobe Z (`v1.2.1` → `v1.2.2`) |
| `release:none` | Mudança sem efeito na aplicação instalada (CI, documentação) | Não publica release |

As versões do Backend e do Frontend são independentes: `v1.2.0` da API não corresponde a `v1.2.0` do site. A carga segue outra regra: o nome traz a data de extração e a versão do schema do banco (`load-AAAAMMDD-V0NN`).

### Acessos necessários para manter o Ratio

| Acesso | Para quê |
| --- | --- |
| Leitura nos quatro repositórios | Baixar releases e consultar a documentação |
| Escrita e o time `code-reviewers` | Evoluir o código e aprovar pull requests para a `main` |
| Administração da organização | Regras de proteção de branch, secrets do CI e times |
| Conta no SonarQube Cloud | Quality gate obrigatório no caminho para a `main` |
| Chave pública do DataJud (CNJ) | Rodar a coleta e gerar cargas novas |

## 5. Pipeline de dados

O Pipeline coleta das fontes públicas, monta o modelo dimensional `dw` num banco de carga próprio e exporta um arquivo SQL que substitui o `dw` inteiro no banco de produção. Ele nunca roda no servidor de produção: precisa de internet, da chave do DataJud e de horas de execução. A atualização é manual e sob demanda, por decisão de projeto (D-17): não há agendador nem alarme de execução perdida.

### Fontes

| Fonte | O que traz | Autenticação |
| --- | --- | --- |
| DataJud (CNJ) | Processos cíveis de TJSP, TJRJ, TJMG e STJ, com as movimentações. É a única fonte que conta nas métricas | Chave pública em `DATAJUD_API_KEY` |
| Dados abertos do STJ | Temas repetitivos (precedentes qualificados) e espelhos de acórdãos dos seis órgãos cíveis | Nenhuma |
| e-SAJ do TJSP | Dados públicos dos processos do TJSP que estão na amostra de um tema | Nenhuma |
| DOAJ, SciELO e 47 repositórios OAI-PMH | Artigos de doutrina | Nenhuma |

Limitações conhecidas das fontes: o STF está no escopo do produto, mas ainda não tem coletor, porque não está no DataJud. Só os temas repetitivos do STJ entram como precedente qualificado. TJRJ, TJMG e STJ bloqueiam acesso automatizado às consultas processuais, então só o TJSP tem dados do caso vindos do site do tribunal.

### O que acontece numa execução

1. **Coleta.** O conteúdo bruto vai para o schema `raw` do banco de carga. Coletar de novo nunca duplica (upsert).
2. **Achatamento.** Cada movimentação vira uma linha em `staging.case_event`. Processos sem número, com assunto penal ou de classe não permitida são descartados.
3. **Modelo dimensional.** Dimensões, fato (grão: uma movimentação de um processo) e pontes no `dw`.
4. **Temas e ligações.** Assuntos da TPU são agrupados em temas com chave estável (`etl.theme_registry`). Doutrina, precedentes e acórdãos são ligados aos temas por embeddings locais, cada ligação com a similaridade e o método.
5. **Configurações e frases.** Parâmetros do score, sinônimos da busca e as frases de cada tema, montadas por template com números do `dw`.
6. **Integridade.** Nove verificações; qualquer violação aborta sem gerar arquivo.
7. **Exportação.** `ratio-load.sql` e `ratio-load.manifest.json`.
8. **Publicação.** `python -m pipeline.publish` cria a release `load-AAAAMMDD-V0NN` no API5-Pipeline.

### Como o resultado de um julgamento é lido

O DataJud não tem campo de resultado. O resultado vem das movimentações, e só seis códigos conferidos contra a tabela oficial da TPU contam na métrica: 219, 220 e 221 (pedido do autor) e 237, 238 e 239 (pedido de quem recorreu). As duas polaridades nunca são somadas. Todo outro código é neutro: na dúvida, fica de fora.

### Verificações de integridade

| Verificação | O que impede |
| --- | --- |
| fact without date | Fato sem data |
| penal subject | Assunto penal na base |
| theme without subject | Tema sem assunto ligado |
| theme key outside the registry | Tema fora do registro de chaves estáveis |
| decision movement not verified | Movimentação não conferida contando na métrica |
| theme summary diverging from the facts | Resumo do tema diferente de uma recontagem direta do fato |
| provenance diverging from the facts | Procedência diferente das linhas de fato e de doutrina |
| judged theme without text | Tema julgado sem frase |
| doctrine link without score or method | Ligação sem similaridade, método ou modelo, ou abaixo do limiar |

### Como gerar uma carga nova

Pré-requisitos: Python 3.12, PostgreSQL 16 para o banco de carga, a API da mesma versão que está em produção e o `.env` com `DATABASE_URL`, `DATAJUD_API_KEY` e, se quiser, `LOAD_FILE_PATH`.

1. Suba a API contra o banco de carga, para ela criar o `dw` na versão certa.
2. Opcionalmente, colete doutrina: `python -m pipeline.harvest_doaj`, `harvest_scielo` e `harvest_oai`.
3. Colete os precedentes: `python -m pipeline.harvest_precedents`.
4. Colete os acórdãos: `python -m pipeline.harvest_rulings`.
5. Rode `python -m pipeline` (com `--top-up` para reforçar temas com menos de 5 julgados).
6. Colete os dados do TJSP: `python -m pipeline.harvest_court_sites`. Com amostra grande leva horas, por causa da espera de 2 s entre chamadas.
7. Rode `python -m pipeline.propose` e registre os novos grupos de assunto em `pipeline/data/theme_merge_groups.json`, depois de revisão humana.
8. Rode `python -m pipeline --skip-harvest` para levar os passos 6 e 7 ao `dw`. Sem ele, os dados do caso ficam vazios, sem erro.
9. Rode `python -m pipeline.publish`. Ele exige o manifesto, a árvore git limpa e uma tag inédita.

Erros de variável ausente, `dw` ausente ou integridade vão para o stderr e terminam com status 1. Detalhes completos em `Documentation/pt_br/Data/etl-documentation.md` do API-5.

### O manifesto da carga

O `ratio-load.manifest.json` traz a versão do schema, a data de extração, a contagem de linhas de cada tabela do `dw`, os processos decididos em mais de um tribunal e as decisões do STJ sem colegiado mapeado. Essas contagens servem para conferir a carga aplicada (seção 10).

## 6. Backend (API)

A API é uma aplicação .NET 10 que só lê o schema `dw` e devolve JSON ao site. Ela roda como serviço do Windows, escuta apenas em `127.0.0.1` e é alcançada pelo proxy do IIS. Ao subir, aplica as migrations do banco; se uma migration falha, a API não sobe.

### Camadas

| Projeto | Responsabilidade |
| --- | --- |
| `Ratio.Api` | Entrada HTTP: controllers, validação, erros em português no formato ProblemDetails, CORS só para `GET`, hospedagem como serviço do Windows, migrations na subida e telemetria |
| `Ratio.Application` | Contratos de leitura (`I*Reader`) e regras que não dependem do banco: dado indisponível, divergência de câmara, citação, escopo declarado e CSV |
| `Ratio.Infrastructure` | Leitores SQL com Dapper e Npgsql, cache e as migrations (DbUp, scripts `VNNN__*.sql`) |
| `Ratio.Domain` | Existe na solução, mas está vazio |

Boa parte da lógica está no banco, não no C#: a busca (`dw.search_themes`, `dw.top_themes`), o score de força e os agregados por tribunal, câmara, ano e instância são funções e views materializadas criadas pelas migrations. Por isso, mudar um cálculo exige uma migration nova e uma carga nova.

### Endpoints

Todas as rotas são `GET`.

| Rota | O que devolve |
| --- | --- |
| `/api/themes?q=...` | Temas que respondem à busca, ordenados pela força, com filtros |
| `/api/themes/{key}` | O tema: score, grau, frase, distribuição, evolução e tribunais |
| `/api/themes/{key}/panels` | Alinhamento por câmara e câmaras divergentes |
| `/api/themes/{key}/cases` | Amostra auditável de processos |
| `/api/themes/{key}/precedents` | Precedentes qualificados ligados ao tema |
| `/api/themes/{key}/rulings` | Acórdãos ligados ao tema |
| `/api/themes/{key}/export` | CSV das decisões do tema |
| `/api/cases/{number}` | Dados de um processo |
| `/health` | Liveness: a API está no ar |
| `/health/ready` | Readiness: o `dw` tem carga publicada (`Pronto`), está vazio (503, `sem carga publicada`) ou o banco está inacessível |

O Swagger fica em `/swagger` no ambiente de desenvolvimento.

### Banco de dados

| Item | Detalhe |
| --- | --- |
| Motor | PostgreSQL 16, com collation ICU `pt-BR` e as extensões `unaccent` e `pg_trgm` criadas por um superusuário (nenhuma migration as cria) |
| Schema `dw` | Modelo dimensional: 1 fato (`fact_case_event`), dimensões, pontes, tabelas de apoio e views materializadas. Na `main`: 24 tabelas e 11 views materializadas |
| Schema `migrations` | Tabela `schema_versions`, o journal do DbUp. A trava de versão da carga lê daqui |
| Migrations | `V001` a `V030` na `main` (31 scripts: há dois `V006`, aceitos de propósito). Só acrescentam: não existe migration de volta |
| Concorrência | O migrador usa advisory lock: se os dois slots sobem juntos, o segundo espera |
| Conexão | `ConnectionStrings:Ratio`, gravada pelo instalador no registro do Windows. Pool de até 40 conexões |

### Cache

A API guarda em cache o que só muda com uma carga nova. A cada 60 s ela confere a data da carga publicada e descarta o cache quando ela muda. Depois de aplicar uma carga, espere até 1 minuto para ver os números novos.

## 7. Frontend (site)

O site é um conjunto de arquivos estáticos em React 19 e TypeScript, servido pelo IIS. Ele chama a API no mesmo endereço em que foi aberto (`/api`), por isso não precisa de CORS em produção. Não há perfis de acesso: todo usuário da intranet vê as mesmas telas, sem login.

### Tecnologia

| Item | Escolha |
| --- | --- |
| Build | Vite, em monorepo com npm workspaces e Turborepo (`ratio/apps/web` e `ratio/packages/ui`) |
| Rotas | TanStack Router; a árvore `routeTree.gen.ts` é gerada e não se edita à mão |
| Chamadas à API | TanStack Query |
| Contrato | Cada resposta da API é conferida por um schema `zod`. Se a API mudar o formato, a tela mostra erro em vez de dado errado |
| Visual | Tailwind e componentes shadcn/ui (`@workspace/ui`) |
| Testes | Vitest, Testing Library e MSW, ao lado de cada arquivo; teste de contrato contra uma API real (`themes.contract.test.ts`) |
| Versões | Node.js 24 e npm 11.12.1, fixados no `package.json` |

### Telas

| Endereço | Tela |
| --- | --- |
| `/` | Início e busca |
| `/busca` | Lista de temas, com filtros |
| `/tema/$key` | Página do tema, com as abas `resumo` e `base` |
| `/processo/$numero` | Dados de um processo |
| `/limitacoes` | Limitações declaradas da base |

### Configuração

A única variável é `VITE_API_URL`, lida no momento do build. Em produção ela fica vazia, para o site chamar a API no próprio endereço. Em desenvolvimento, aponta para `http://127.0.0.1:5000`, em `apps/web/.env.local`.

### Onde mexer

| Mudança | Pasta |
| --- | --- |
| Texto ou bloco de uma tela | `src/features/<tela>` |
| Página nova | `src/routes` e `src/features` |
| Dado novo da API | `src/api`, com o schema `zod` da resposta |
| Peça usada em várias telas (proveniência, escopo, estado vazio, figura) | `src/components` |

## 8. Infraestrutura, ambientes e implantação

O Ratio roda inteiro num Windows Server da intranet e é instalado por scripts PowerShell que ficam em `deploy/` do API5-Backend. Os scripts conferem os pré-requisitos, trocam a versão sem tirar o sistema do ar (blue-green) e desfazem sozinhos o que fizeram quando algo falha. Esta seção resume o processo; o passo a passo completo, com as decisões e a recuperação de falhas, está na documentação do Deploy (`DevOps/deploy/README.md` no API-5).

### Ambientes

| Ambiente | Para quê |
| --- | --- |
| Desenvolvimento | Máquina de quem desenvolve, com PostgreSQL em contêiner (seção 11) |
| CI (GitHub Actions) | Testes, análise de qualidade e uma instalação completa num Windows com IIS antes de cada `main` |
| Homologação | VM Windows (4 vCPU, 8 GB) usada para ensaiar instalação, teste de carga e monitoramento |
| Produção | Windows Server na intranet |

### Requisitos do servidor

| Item | Exigência |
| --- | --- |
| Sistema | Windows Server 2019 ou mais novo (build 17763+). Windows Server 2022 precisa das atualizações cumulativas (funcionou no build 20348.5622) |
| Disco | Pelo menos 5 GB livres em `C:` |
| Permissão | Administrador local, numa sessão RDP interativa |
| PowerShell | Windows PowerShell 5.1, com `curl.exe` |
| IIS | O instalador habilita os recursos e instala URL Rewrite e ARR a partir da pasta `pre-requisitos` |
| Microsoft Edge | 111 ou mais novo; o instalador instala a partir de `pre-requisitos` se faltar |
| .NET | Não precisa: a API é publicada *self-contained* para `win-x64` |
| PostgreSQL | 16, no próprio servidor ou em outro da mesma rede, com collation ICU `pt-BR` e as extensões `unaccent` e `pg_trgm` |
| Porta 80 | Livre para o site `Ratio`. O instalador para o "Default Web Site" e libera a regra de firewall HTTP |

A capacidade de CPU, memória e disco com a base completa ainda não foi medida (seção 10).

### O que fica instalado

| Item | Valor |
| --- | --- |
| Pasta raiz | `C:\Ratio`, com as versões em `C:\Ratio\versoes` e o estado em `C:\Ratio\estado.json` |
| Logs | `C:\ProgramData\Ratio\logs` (instalação, volta de versão e API) |
| Serviços da API | `RatioApi-A` (porta 5001) e `RatioApi-B` (porta 5002), só em `127.0.0.1`, cada um com a conta virtual `NT SERVICE\RatioApi-X` |
| Site IIS | `Ratio`, porta 80, pool `Ratio`. O site de ensaio `Ratio-previa` usa a porta 8090 durante a troca |
| Conexão do banco | Registro `HKLM:\SOFTWARE\Ratio\ConexaoBanco`, acessível só a Administradores e SYSTEM |
| Versões guardadas | A ativa e a anterior. As mais antigas são apagadas a cada instalação |

O `web.config` do site repassa `/api/*` e `/health*` para a porta do slot ativo, devolve o `index.html` para as rotas do site e define os cabeçalhos `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` e `Referrer-Policy: same-origin`.

### Preparar o banco (uma vez, pelo DBA)

As migrations da API criam todo o `dw`, mas não criam o banco, o usuário nem as extensões. O usuário da API precisa ser dono do banco, porque a API aplica as migrations ao subir. Como superusuário, no `psql`:

```sql
CREATE ROLE ratio_api LOGIN PASSWORD '<senha forte>';
CREATE DATABASE ratio OWNER ratio_api TEMPLATE template0 ENCODING 'UTF8' LOCALE_PROVIDER icu ICU_LOCALE 'pt-BR' LOCALE 'C';
\c ratio
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

Os parâmetros de collation são os mesmos do banco usado no teste de aceitação do CI. Os nomes `ratio` e `ratio_api` são os padrões que o instalador sugere; podem ser outros. A senha não pode conter `;` nem aspas.

### Obter os arquivos de uma versão

Cada versão é publicada nas releases do GitHub, com um `.sha256` ao lado de cada zip.

| Arquivo | Repositório |
| --- | --- |
| `ratio-api-vX.Y.Z-win-x64.zip` e `.sha256` | API5-Backend |
| `ratio-web-vX.Y.Z.zip` e `.sha256` | API5-Frontend |
| `ratio-load-AAAAMMDD-V0NN.zip` e `.sha256` | API5-Pipeline |

Numa máquina com acesso ao GitHub, monte a pasta de origem assim e envie com `enviar-ratio.bat <destino> [vX.Y.Z]`, que copia, confere o hash de cada arquivo no destino e registra tudo em `%TEMP%\ratio-envio-*.log`:

```
instalador\        instalar-ratio.*, voltar-versao.*, ratio-comum.ps1, web.config
pre-requisitos\    rewrite_amd64_en-US.msi, requestRouter_amd64.msi, MicrosoftEdgeEnterpriseX64.msi
vX.Y.Z\            um ratio-api-*-win-x64.zip e um ratio-web-*.zip, cada um com o .sha256
```

O destino é a pasta `ratio-entrada` do servidor, por exemplo `\\<servidor>\ratio-entrada`.

### Primeira instalação

1. Prepare o banco (acima) e confirme que o servidor da aplicação alcança o PostgreSQL.
2. Envie os arquivos para `ratio-entrada`.
3. No servidor, numa sessão RDP, rode `instalar-ratio.bat` a partir de `ratio-entrada`. Ele pede elevação de administrador.
4. Responda servidor, porta, banco, usuário e senha do banco, ou passe `-BancoServidor`, `-BancoPorta`, `-BancoNome`, `-BancoUsuario` e `-BancoSenha`.
5. Acompanhe as oito etapas: servidor, Edge, arquivos da versão (hash), banco, IIS, subida do slot novo, troca e conferência final.
6. Ao final, o slot A está ativo e o site responde em `http://<servidor>/`. O aviso "o banco ainda nao tem a carga de dados" é esperado até a primeira carga.
7. Aplique a primeira carga de dados (abaixo).

**Como conferir:** `http://<servidor>/health` responde `Saudável`, e `http://<servidor>/health/ready` responde 200 com `Pronto` depois da carga.

### Atualizar para uma versão nova

1. Faça o backup do banco (seção 10), porque a versão nova pode trazer migrations.
2. Envie a pasta `vX.Y.Z` nova para `ratio-entrada`.
3. Rode `instalar-ratio.bat`. A conexão salva é reaproveitada; use `-ReconfigurarBanco` para trocá-la.
4. O instalador sobe a versão no slot livre, aplica as migrations, confere `/health` (até 90 s) e `/health/ready`, ensaia o site na porta 8090, aponta o IIS para a versão nova e, 10 s depois, para o slot antigo.
5. Se a versão nova traz uma migration nova, aplique a carga gerada para essa versão de schema.

Se qualquer etapa falhar, o instalador desfaz o que fez, imprime "A operacao NAO foi concluida" com o caminho do log e, na maioria dos casos, "A versao X continua no ar, sem nenhuma alteracao". Rodar de novo uma versão que já está ativa responde "Nada a fazer"; use `-Reinstalar` para forçar.

### Voltar para a versão anterior

1. No servidor, rode `C:\Ratio\voltar-versao.bat` (`-Sim` dispensa a confirmação).
2. O script sobe o slot anterior, confere a saúde, ensaia o site, aponta o IIS de volta e para o slot atual.
3. Rodar de novo volta para a outra versão. Só uma versão anterior fica guardada.

A volta de versão não desfaz migrations: o banco é compartilhado pelos dois slots. Se a versão nova mudou o schema de um jeito que a anterior não entende, restaure o backup feito antes da atualização.

### Aplicar uma carga de dados

Nenhum script do Deploy aplica a carga: é um procedimento manual com `psql`. O arquivo só funciona num banco que está na mesma versão de schema para a qual foi gerado.

1. Faça o backup do banco.
2. Confira o hash do zip no PowerShell, comparando com o `.sha256`:

   ```
   (Get-FileHash .\ratio-load-AAAAMMDD-V0NN.zip -Algorithm SHA256).Hash.ToLower()
   ```
3. Extraia o zip. Ele traz o `ratio-load.sql`, o hash dele e o `ratio-load.manifest.json`.
4. Confira a versão do schema do banco; ela deve ser a mesma do nome da carga (`V0NN`):

   ```sql
   SELECT max(scriptname) FROM migrations.schema_versions;
   ```
5. Aplique:

   ```
   psql -h <servidor do banco> -U <usuário da API> -d <banco> -v ON_ERROR_STOP=1 -f ratio-load.sql
   ```
6. Espere até 1 minuto e confira `/health/ready` (200, `Pronto`) e uma contagem contra o manifesto, por exemplo `SELECT count(*) FROM dw.fact_case_event;`.

A carga é uma transação só: trava de versão, `TRUNCATE` de todo o `dw`, dados, atualização das views e `COMMIT`. Se falhar em qualquer ponto, o banco fica com os dados anteriores. Os erros "O banco não foi migrado pela API" e "Versão de schema diferente" param a carga antes de apagar qualquer coisa.

### Instalar o monitoramento

A stack de monitoramento fica em `observability/` do API5-Backend, fora das releases. Ela é instalada depois do primeiro deploy.

1. Numa máquina com internet, rode `Get-ObservabilityArtifacts.ps1 -Destination <pasta>`. Ele baixa Prometheus 3.15.0, Loki 3.7.8, Tempo 3.1.1, Alloy 1.20.1, Grafana 13.2.3 e WinSW 2.12.0 e confere o SHA256 de cada um. Leve a pasta ao servidor.
2. No servidor, numa console RDP (os scripts que pedem senha travam por acesso remoto), rode `Install-Observability.ps1 -ArtifactsPath <pasta>` como administrador. Na primeira vez, ele pede a senha do `admin` do Grafana.
3. Rode `Initialize-PostgresMonitoring.ps1 -PostgresBin <pasta bin do PostgreSQL> -PostgresService <serviço do PostgreSQL>`. Ele habilita `pg_stat_statements` (pode reiniciar o PostgreSQL), cria o papel `ratio_monitor`, só de leitura de monitoramento, e grava `RATIO_MONITOR_DSN` no serviço do Alloy.
4. No IIS: habilite `Web-WebSockets`, ligue `preserveHostHeader` no ARR e crie em `globalRules` a regra `^monitoramento(/.*)?$` para `http://127.0.0.1:3000/monitoramento{R:1}`, com `stopProcessing`.
5. Defina `OpenTelemetry__Endpoint=http://127.0.0.1:4317` no ambiente do serviço ativo da API e reinicie o serviço.

**Atenção:** o instalador da API regrava o ambiente dos serviços a cada instalação e a cada volta de versão, e apaga o `OpenTelemetry__Endpoint`. Refaça o passo 5 depois de toda troca de versão, até que o instalador passe a preservar essa variável.

### Pendências de implantação conhecidas

- A stack de monitoramento foi instalada só na VM de homologação, nunca num servidor de produção.
- As sondas do Alloy apontam para a porta 5000, mas a API usa 5001 e 5002: os painéis "API no ar" e "Dado pronto" ficam vermelhos com a API funcionando, e o painel de serviços não mostra `RatioApi-A` e `RatioApi-B`. A correção está em aberto.
- Não há script de desinstalação do monitoramento.
- O Alloy pode ficar parado após reiniciar o servidor (visto na VM); rode `Start-Service Alloy`.
- `/monitoramento/` só foi testado a partir de uma única máquina, nunca de outra estação da rede nem por HTTPS.

## 9. Segurança, acessos e LGPD

O Ratio tem uma superfície de ataque pequena: só lê dados públicos, não tem login, não grava nada do usuário e não depende de internet para funcionar. A segurança depende sobretudo de manter a API e o monitoramento presos ao `127.0.0.1`, o site restrito à intranet e as credenciais do banco sob controle restrito.

### Controles que já existem

| Controle | Como funciona |
| --- | --- |
| API só local | Os serviços escutam em `127.0.0.1:5001` e `:5002`. O instalador falha se a API escutar fora do localhost |
| Somente leitura | Todas as rotas são `GET`; CORS só para `GET` e, em produção, sem origens liberadas |
| Contas de serviço mínimas | Cada slot roda com a conta virtual `NT SERVICE\RatioApi-X`, com escrita só na pasta de logs e leitura na própria pasta |
| Segredo fora do código | A conexão do banco fica no registro `HKLM:\SOFTWARE\Ratio\ConexaoBanco`, só para Administradores e SYSTEM, e entra no serviço como `ConnectionStrings__Ratio`. Sem ela, a API não sobe e nomeia a variável |
| Integridade dos pacotes | Todo zip de versão e de carga tem SHA256 conferido no envio e na instalação |
| Cabeçalhos HTTP | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, sem `X-Powered-By` |
| Monitoramento local | Todas as portas da stack escutam só em `127.0.0.1`. O Grafana não tem cadastro nem acesso anônimo, exige senha forte (12+ caracteres) e roda em modo offline. Nenhum dado de monitoramento sai do servidor |
| Papel de monitoramento | `ratio_monitor`: sem superusuário, sem criar banco ou papel, até 5 conexões, membro de `pg_monitor` |
| Privacidade nas métricas | A métrica de buscas sem resultado não registra o texto buscado, e os traces escondem a query string |

### Credenciais do Ratio

| Credencial | Onde fica | Quem precisa |
| --- | --- | --- |
| Superusuário do PostgreSQL | Cofre de senhas | DBA: criar o banco e as extensões, restaurar backup, preparar o monitoramento |
| Usuário da API (dono do banco) | Registro do Windows, gravado pelo instalador | Instalação, backup e aplicação de carga |
| `admin` do Grafana | Definida na instalação do monitoramento | Operação; troca com `Reset-GrafanaAdminPassword.ps1` |
| `RATIO_MONITOR_DSN` | Ambiente do serviço Alloy, gerada pelo script | Ninguém precisa digitá-la |
| Chave do DataJud | `.env` de quem gera cargas, nunca versionado | Equipe que gera cargas |
| Acessos ao GitHub e ao SonarQube Cloud | Contas da organização | Equipe de desenvolvimento |

### Regras para o banco de produção

| Pode | Não pode, fora de procedimento combinado |
| --- | --- |
| Aplicar a carga oficial da mesma versão da API | Aplicar carga de outra versão ou editada à mão |
| Fazer, guardar e restaurar backup | Apagar ou editar `migrations.schema_versions` |
| Consultar os dados pelo Ratio | Dar a senha do usuário da API a outra aplicação |
| Pedir uma correção ou uma carga nova | Mudar tabelas, views, funções ou corrigir números direto no banco |

Uma correção urgente direto no banco é exceção: backup antes, script revisado, registro do que foi feito e, se mudou estrutura, uma migration depois que reproduza a mudança.

### LGPD e dados processuais

- Os dados vêm de fontes públicas oficiais (DataJud, dados abertos do STJ, consulta pública do e-SAJ) e de repositórios acadêmicos abertos. Nenhum dado de usuário do Ratio é coletado ou guardado.
- Os processos e os nomes de magistrados e partes que aparecem são os que a fonte oficial já expõe. O requisito NFR-21 pede que processo em segredo de justiça nunca seja exibido; o Pipeline não tem um filtro próprio de nível de sigilo e depende de a fonte pública só publicar processos públicos. Esse ponto precisa ser validado e a decisão, registrada.
- Os backups têm os dados do Ratio: ficam em local com acesso restrito e não vão para repositório nem para fora da rede interna.
- Os acervos de doutrina e de acórdãos respeitam a licença das fontes (os espelhos do STJ são Creative Commons Atribuição). Tribunais que proíbem robôs ou exigem captcha não são coletados.

### Recomendações de segurança

1. Publicar o site com HTTPS no IIS, com certificado da intranet. Hoje o instalador cria o site só na porta 80.
2. Restringir o acesso ao site e a `/monitoramento/` à rede interna no firewall, conforme o NFR-17.
3. Guardar as credenciais em cofre e trocar a senha do usuário da API e do `admin` do Grafana quando alguém com acesso deixar o projeto.
4. Manter o Windows Server com as atualizações cumulativas em dia.
5. Rever esta seção antes de qualquer funcionalidade que grave dados ou que use um modelo de linguagem externo: o NFR-18 exige que ele seja opcional, auditado e com teto de custo.

## 10. Operação

O Ratio é acompanhado pelo Grafana em `http://<servidor>/monitoramento/` e pelas sondas `/health` e `/health/ready`. Não há alertas configurados: as cores dos painéis são só visuais e nada envia notificação. Por isso a rotina de verificação abaixo é a principal defesa enquanto não houver alertas.

### Sinais de saúde

| Sinal | Saudável | Onde ver |
| --- | --- | --- |
| API no ar | `GET /health` responde 200 `Saudável` | Navegador, painel "API no ar" |
| Dado pronto | `GET /health/ready` responde 200 `Pronto` com a data de extração | Navegador, painel "Dado pronto" e "Estado do DW" |
| Serviços | O slot ativo (`RatioApi-A` ou `RatioApi-B`) Running e Automático; o outro parado e Manual | `Get-Service RatioApi-*` |
| Banco | `pg_up` = 1, cache hit acima de 99% | Painel "Ratio · Banco" |
| Tempo de resposta | P95 abaixo de 1 s (verde); laranja a partir de 1 s, vermelho a partir de 3 s | Painel "Ratio · Visão geral" |
| Erros | 5xx abaixo de 1% das requisições | Painel "Erros 5xx" |
| Servidor | CPU, memória e disco abaixo de 80% | Painel "Ratio · Servidor" |
| Versão do schema | Igual ao último script da API instalada | `SELECT max(scriptname) FROM migrations.schema_versions;` |

### Painéis do Grafana

Os seis painéis ficam na pasta "Ratio", são recarregados dos arquivos a cada 60 s e não se editam pela tela.

| Painel | O que mostra |
| --- | --- |
| Ratio · Visão geral (início) | API no ar, dado pronto, estado do `dw`, idade da última carga, requisições por minuto, P50/P95/P99 e erros 5xx |
| Ratio · API | Por rota: requisições, P95 e erros; memória, GC e threads do .NET; requisições lentas e com erro (Tempo); logs (Loki) |
| Ratio · Dados | Linha do tempo do estado do `dw`, idade da carga e buscas sem resultado |
| Ratio · Banco | Conexões, tamanho, cache hit, commits e rollbacks, locks e as 10 consultas mais custosas |
| Ratio · Servidor | CPU, memória, disco, rede, IIS e o estado dos serviços do Ratio |
| Ratio · Carga | Resultados de teste de carga k6; vazio em produção |

A "Idade da última carga" mede a data de extração dos dados, não a data em que a carga entrou no banco. Mostrar semanas logo depois de uma carga é esperado.

### Logs e retenção

| O quê | Onde | Retenção |
| --- | --- | --- |
| Log da API | `C:\ProgramData\Ratio\logs\ratio-A-<data>.log` e `ratio-B-<data>.log` | 30 arquivos diários |
| Instalação e volta de versão | `C:\ProgramData\Ratio\logs\instalacao-*.log` e `voltar-versao-*.log` | Sem limpeza automática |
| Métricas (Prometheus) | `C:\ProgramData\Ratio\observability\prometheus\data` | 30 dias |
| Logs centralizados (Loki) | `C:\ProgramData\Ratio\observability\loki\data` | 15 dias |
| Traces (Tempo) | `C:\ProgramData\Ratio\observability\tempo\data` | 15 dias |
| Serviços da stack (WinSW) | `C:\Program Files\Ratio\observability\<componente>\logs` | 8 arquivos de 10 MB |

O log da API segue o formato `{Timestamp} [{Level}] {TraceId} {SpanId} {SourceContext} {Message}`, nível Information. O `TraceId` liga a linha de log ao trace no Tempo.

### Backup e restauração

Faça backup antes de instalar uma versão nova, antes de cada carga e numa rotina periódica. O backup precisa do `pg_dump` da mesma versão do PostgreSQL ou mais nova.

1. Gere: `pg_dump -h <servidor do banco> -U <usuário da API> -d <banco> -Fc -f ratio-AAAAMMDD.dump`
2. Confira: `pg_restore -l ratio-AAAAMMDD.dump` deve listar `SCHEMA - dw` e `SCHEMA - migrations`.
3. Guarde em local com acesso restrito.

Para restaurar, pare `RatioApi-A` e `RatioApi-B` e rode como **superusuário** (o backup recria as extensões; com o usuário da API falha em `must be owner of extension pg_trgm`):

```
pg_restore -h <servidor do banco> -U <superusuário> -d <banco> --clean --if-exists --exit-on-error ratio-AAAAMMDD.dump
```

Depois confira a versão do schema, suba o serviço ativo e verifique `/health/ready`. O procedimento foi testado em contêiner Linux em 04/12/2026, mas ainda não no Windows Server: recomenda-se ensaiar a restauração num banco de teste antes de precisar dela.

O Ratio não precisa de backup de arquivos além do banco: as versões podem ser baixadas de novo das releases. Vale guardar o `grafana.db` (`C:\Program Files\GrafanaLabs\grafana\data`), que tem os usuários do Grafana.

### Rotina recomendada

O projeto não definiu uma agenda formal; esta é a rotina recomendada.

| Frequência | Tarefa |
| --- | --- |
| Diária | Abrir "Ratio · Visão geral": API no ar, dado pronto, P95 e erros 5xx |
| Semanal | Disco, CPU e memória em "Ratio · Servidor"; serviços da stack e Alloy rodando |
| Mensal | Backup do banco restaurado num banco de teste; revisão da retenção e do espaço ocupado pelo monitoramento; atualizações do Windows |
| A cada carga ou versão | Backup antes; conferência do manifesto, de `/health/ready` e da versão do schema depois |
| Semestral | Decidir se é hora de uma carga nova: a base envelhece desde a data de extração |

### Capacidade e desempenho

A meta do teste de carga é P95 abaixo de 500 ms com 100 usuários simultâneos. No runner do CI ela passa com folga (P95 de 9,2 ms). Na VM de homologação com 4 vCPU e 8 GB, a última medição (26/11/2026) teve 0% de falhas e P95 de 7,01 s, ou seja, a meta não é atingida nessa máquina. Nenhuma medição foi feita com a base completa nem no servidor de produção, e nenhuma meta de desempenho foi acordada com o PO. Recomenda-se medir no servidor real antes de abrir o uso a muitas pessoas e dimensionar CPU, memória e disco a partir disso (NFR-15).

Sob sobrecarga do banco, a API responde 503 com `Retry-After: 5` e a mensagem "O banco de dados está ocupado", em vez de travar.

## 11. Manutenção e evolução

Toda mudança entra por pull request, passa pelo CI e só chega ao servidor como uma release instalada pelos scripts. Esta seção resume o que a equipe que evoluir o Ratio precisa seguir; o detalhe está em `Documentation/pt_br` do API-5 (Arquitetura, DevOps, Scrum).

### Rodar na própria máquina

Pré-requisitos: .NET SDK 10 (versão exata no `global.json` do Backend), Node.js 24 com npm 11, Python 3.12 e Docker.

1. Banco:

   ```bash
   docker run -d --name ratio-pg -e POSTGRES_PASSWORD=<senha local> -e POSTGRES_DB=ratio -e POSTGRES_INITDB_ARGS="--locale-provider=icu --icu-locale=pt-BR --encoding=UTF8 --locale=C.utf8" -p 5432:5432 postgres:16
   docker exec ratio-pg psql -U postgres -d ratio -c "CREATE EXTENSION IF NOT EXISTS unaccent; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
   ```
2. API, na pasta `Ratio/` do API5-Backend. Ela cria o `dw` ao subir; confira `http://127.0.0.1:5000/health` e o Swagger em `/swagger`:

   ```bash
   ConnectionStrings__Ratio="Host=127.0.0.1;Port=5432;Database=ratio;Username=postgres;Password=<senha local>" dotnet run --project Ratio.Api
   ```
3. Dados de exemplo, na raiz do API5-Backend:

   ```bash
   docker exec -i ratio-pg psql -U postgres -d ratio -v ON_ERROR_STOP=1 < acceptance/sample-load.sql
   ```
4. Site, na pasta `ratio/` do API5-Frontend: `npm ci`, crie `apps/web/.env.local` com `VITE_API_URL=http://127.0.0.1:5000` e rode `npm run dev`. Abra `http://localhost:5173`.
5. Pipeline, só para mexer na carga: crie o `.venv`, `pip install -r requirements.txt`, copie `.env.example` para `.env` e aponte `DATABASE_URL` para um banco já migrado pela API. `python -m pipeline.sample` gera uma carga sem acessar as fontes.

### O que o CI verifica

| Repositório | Workflow e jobs | O que garante |
| --- | --- | --- |
| API5-Backend | `Backend CI`: `Backend checks`, `Database checks`, `Backend quality` | Build, testes de unidade (xUnit, Moq), testes de banco e de integração contra PostgreSQL 16 real (Testcontainers), quality gate do Sonar |
| API5-Backend e API5-Frontend | `Acceptance` | Instalação completa num Windows Server com IIS, banco vazio, carga de amostra, busca e tema respondendo pelo IIS, teste de contrato e teste de carga k6 |
| API5-Frontend | `Frontend CI`: `Frontend checks`, `Frontend quality` | Formatação, lint, tipos, testes (Vitest) e quality gate |
| API5-Pipeline | `Pipeline CI`: `Pipeline checks`, `Pipeline quality`, `Pipeline compatibility` | `ruff` e `pytest`; a API migra um banco, o Pipeline monta a amostra, e `/health/ready` e `/api/themes` respondem; a cópia do schema bate com as migrations |
| Backend e Frontend | `Release` | Publica o zip e o hash quando o CI da `main` passa, conforme o rótulo `release:*` |

O quality gate (Sonar way) exige nota A em confiabilidade, segurança e manutenibilidade, pelo menos 80% de cobertura no código novo e no máximo 3% de duplicação. Se o CI ou o Acceptance ficar vermelho numa branch protegida, quem fez o último merge o reverte primeiro e investiga depois.

### Regras de evolução

- **Banco:** toda mudança de estrutura é uma migration nova `VNNN__descricao.sql`, com número único. Nunca edite nem renomeie uma migration já aplicada; o DbUp identifica o script pelo nome. As migrations só acrescentam: para remover algo, primeiro a versão anterior da API deixa de usá-lo.
- **Depois de uma migration:** regrave a cópia do schema do Pipeline (`scripts/refresh_test_schema.py`) e gere uma carga na versão nova. A produção recebe as duas coisas juntas: a release da API e a carga da mesma versão.
- **Cálculos:** score, percentuais e agregados vivem em funções e views materializadas do banco. Mudar um cálculo é migration nova mais carga nova.
- **Rastreabilidade:** todo número novo na tela precisa de fonte, data de extração, escopo e `n`; dado ausente é explicado, nunca preenchido.
- **Sem IA nos números:** nenhum modelo de linguagem na carga nem na consulta.
- **Testes primeiro:** o desenvolvimento segue TDD (um commit `test:` que falha, depois o `feat:` ou `fix:`).

### Onde mexer

| Quero... | Onde |
| --- | --- |
| Mudar texto ou bloco de tela | Frontend, `src/features/<tela>` |
| Mostrar um dado que já está no `dw` | Backend: contrato em `Ratio.Application/Abstractions`, leitor em `Ratio.Infrastructure/Persistence`, registro em `DependencyInjection.cs`, controller em `Ratio.Api/Controllers`. Frontend: `src/api` com schema `zod` |
| Mudar regra de exibição sem banco (dado indisponível, citação) | Backend, `Ratio.Application` |
| Mudar um cálculo | Migration nova no Backend; cópia do schema e carga nova no Pipeline |
| Trazer dado de uma fonte nova | Coletor e montagem no Pipeline; migration para a tabela nova no Backend |
| Ajustar sinônimos da busca, grupos de temas ou fontes de doutrina | `pipeline/data/` do Pipeline, seguido de carga nova |
| Mudar a instalação | Backend, `deploy/` |
| Mudar o monitoramento | Backend, `observability/` e `Ratio.Api/Observability` |

### Trabalho em aberto

| Item | Situação |
| --- | --- |
| Temas que mudaram e antes e depois do tema repetitivo do STJ | Em desenvolvimento nas branches `us42` e `us43`, fora da `main`; no Backend, elas trazem as migrations `V031` a `V035` |
| Carga na versão nova do schema | Depois que essas duas funcionalidades entrarem na `main`, regravar a cópia do schema no Pipeline e publicar a carga na versão nova |
| Monitoramento depois da troca de versão | Corrigir a porta das sondas do Alloy, o filtro de serviços e a perda do `OpenTelemetry__Endpoint` na troca de versão |
| Alertas | Nenhuma regra de alerta existe |
| STF | No escopo do produto, sem coletor (não está no DataJud) |
| Backup no Windows | Procedimento testado só em contêiner Linux |
| Desempenho | Meta de P95 abaixo de 500 ms não atingida na VM de homologação; sem medição no servidor de produção |
| Release | O workflow de release recompila o código em vez de reaproveitar o artefato testado no CI |
| Aba no endereço | A aba aberta na tela do tema não aparece na URL; prevista, não entregue |

## 12. Solução de problemas

Comece sempre pelo log: o da instalação (`C:\ProgramData\Ratio\logs\instalacao-*.log`), o da API (`ratio-A-*.log` ou `ratio-B-*.log`) ou a saída do `psql`. Os scripts terminam toda falha com "A operacao NAO foi concluida" e, na maioria dos casos, deixam a versão anterior no ar sem alteração.

### Instalação e troca de versão

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "execute como administrador" | Script sem elevação | Rode o `.bat`, que pede elevação, numa sessão RDP |
| "existe uma instalacao no formato antigo (servico 'RatioApi')" | Instalação anterior ao modelo de dois slots | Remova o serviço antigo com apoio de quem desenvolve |
| "esta corrompido (sha256 nao confere)" ou "chegou diferente da origem" | Arquivo incompleto na cópia | Envie os arquivos de novo |
| "nao consegui conectar em host:porta" | PostgreSQL parado ou recusando o servidor da aplicação | Confira o serviço, o `pg_hba.conf` e o firewall do banco |
| "a senha ... esta errada" ou "o banco ou o usuario ... nao existe" | Dados de conexão errados | Rode de novo com `-ReconfigurarBanco` |
| "a extensao X nao esta instalada" | Faltou `CREATE EXTENSION` | O DBA cria `unaccent` e `pg_trgm` como superusuário |
| "o usuario ... nao pode criar objetos" | O usuário da API não é dono do banco | Torne-o dono (`ALTER DATABASE ... OWNER TO ...`) |
| "a versao X nao subiu" com as últimas linhas do log | Banco, extensão, permissão ou migration falhou | Leia o log; se diz `A migration <script> falhou.`, chame quem desenvolve |
| "A API nao chegou a gravar log" | Arquivos da versão corrompidos ou incompletos | Envie e instale de novo |
| A API não sobe com erro de "CET" | Windows Server 2022 sem atualizações cumulativas | Instale as atualizações |
| "o site Ratio nao iniciou no IIS" | Porta 80 ocupada por outro site | Libere a porta 80 |
| "a versao nova nao enxerga os dados" | A versão nova aponta para outro banco | Confira a conexão com `-ReconfigurarBanco` |
| "nao ha versao anterior guardada" | Primeira instalação ou arquivos removidos | Não há para onde voltar; reinstale a versão desejada |

### Dados e carga

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| `/health/ready` com 503 `sem carga publicada` | Banco sem carga | Aplique a carga da versão de schema instalada |
| `/health/ready` com 503 `banco inacessível` | PostgreSQL fora do ar ou conexão inválida | Confira o serviço do banco e a conexão |
| A carga para com "O banco não foi migrado pela API" | A API nunca subiu contra esse banco | Suba a API contra ele e aplique de novo |
| A carga para com "Versão de schema diferente" | Carga e API de versões diferentes | Use a carga gerada para a versão de schema da API no ar |
| A carga falha com outro erro | Problema no arquivo ou no banco | Nada mudou no banco; guarde a saída e chame quem gera as cargas. Não repita sem entender |
| A carga entrou com dados errados | Carga com problema | Aplique a carga anterior da mesma versão ou restaure o backup feito antes |
| Números antigos depois de uma carga | Cache da API | Espere até 60 s |
| `pg_restore` falha em `must be owner of extension pg_trgm` | Restauração com o usuário da API | Restaure com o superusuário |
| Respostas 503 com "O banco de dados está ocupado" | Pool de conexões esgotado ou erro transitório | Veja "Ratio · Banco" e a CPU; se for recorrente, avalie o dimensionamento |

### Monitoramento

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| "API no ar" e "Dado pronto" vermelhos com a API funcionando | Sondas do Alloy apontam para a porta 5000 | Problema conhecido, com correção em aberto; confira `/health` direto |
| Painel de serviços não mostra a API | Filtro do Alloy não cobre `RatioApi-A` e `RatioApi-B` | Problema conhecido, com correção em aberto |
| A telemetria da API sumiu depois de uma troca de versão | O instalador apagou `OpenTelemetry__Endpoint` | Defina de novo no serviço ativo e reinicie |
| Painéis com "No data" e 403 em POST ou WebSocket | `preserveHostHeader` desligado no ARR | Ligue-o |
| `/monitoramento/` abre o Ratio | Regra no `web.config` do site em vez de `globalRules` | Mova a regra para `globalRules` |
| Grafana Live não conecta | Falta o recurso de WebSocket | Instale `Web-WebSockets` |
| `pg_up` = 0 | Falta `RATIO_MONITOR_DSN` | Rode `Initialize-PostgresMonitoring.ps1` |
| "Banco inacessível" logo após reiniciar a API | Série da instância anterior ainda visível | Espere 5 minutos |
| Alloy parado após reiniciar o servidor | Serviço sobe antes das dependências | `Start-Service Alloy` |
| Script espera a senha para sempre | Rodado por acesso remoto | Rode numa console RDP |

### Quando escalar

Chame a equipe de desenvolvimento quando uma migration falhar, quando a carga falhar com erro que não está nesta tabela, quando um número parecer errado ou quando for preciso mudar estrutura do banco. Leve o log, a versão instalada (`C:\Ratio\estado.json`), a versão do schema e o nome da carga aplicada.

## 13. Glossário e referências

### Glossário

O código usa os termos em inglês; a tela, em português.

| Termo | No código | O que é |
| --- | --- | --- |
| Tema | `theme`, `dim_theme` | O que o usuário pesquisa: um ou mais assuntos da TPU agrupados como uma tese. A chave não muda entre cargas. Não confundir com tema repetitivo |
| Assunto | `subject`, `dim_subject` | Classificação oficial do que o processo trata, na TPU |
| TPU | `tpu.json` | Tabelas Processuais Unificadas do CNJ: classes, assuntos e movimentações |
| DataJud | `datajud.py` | Base pública do CNJ com os processos e as movimentações; fonte das métricas |
| Movimentação | `fact_case_event`, `dim_movement` | Cada registro do andamento de um processo; o resultado só aparece aqui |
| Polaridade | `polarity` | De quem é o pedido acolhido: do autor ou de quem recorreu. Nunca se somam |
| Julgado | `judged` | Processo com resultado que conta na métrica |
| Grau, instância | `level` | Primeiro grau, segundo grau ou tribunal superior |
| Órgão julgador | `judging_body` | Vara, câmara, turma ou seção que decidiu |
| Câmara divergente | `PanelDivergence` | Câmara a 20 pontos ou mais do próprio tribunal, com pelo menos 5 julgados |
| Força do entendimento | `strength` | Score de 0 a 100 com o grau Consolidada, Dominante, Em formação ou Divergente, a partir de 10 julgados |
| Precedente qualificado | `precedent` | Súmula, tema repetitivo, IRDR, IAC ou repercussão geral. Hoje a base tem os temas repetitivos do STJ |
| Acórdão, ementa | `ruling` | Decisão de um colegiado e o resumo publicado dela |
| Doutrina | `doctrine` | Artigos acadêmicos de direito ligados aos temas |
| Proveniência | `provenance` | Fonte e data de extração de cada número |
| Escopo | `scope` | Tribunais cobertos, declarados em toda tela com números |
| `dw` | schema | O Data Warehouse: modelo dimensional que a API lê |
| Carga | `ratio-load.sql` | Arquivo que substitui todo o `dw` no banco de produção |
| Manifesto | `ratio-load.manifest.json` | Versão do schema, data de extração e contagens da carga |
| Versão do schema | `V0NN`, `migrations.schema_versions` | Última migration aplicada; a carga só entra num banco nessa versão |
| Migration | `VNNN__*.sql` | Script que cria ou muda a estrutura do banco, aplicado pela API ao subir |
| Slot | `RatioApi-A`, `RatioApi-B` | Cada uma das duas instalações da API usadas na troca de versão |
| Blue-green | — | Troca de versão em que a nova sobe ao lado da antiga e só recebe tráfego depois de conferida |
| Liveness, readiness | `/health`, `/health/ready` | Sondas: a API está no ar; a API tem dados para servir |

### Documentação de referência

Todos os caminhos abaixo estão no repositório [API-5](https://github.com/Concord-API/API-5), em `Documentation/pt_br`.

| Documento | Quando consultar |
| --- | --- |
| `README.md` | Visão do produto e regras de branch, commit e release |
| `Architecture/README.md` | Arquitetura em níveis C4 e as decisões (ADR) |
| `Data/etl-documentation.md` | Fontes, transformações, carga e problemas do ETL |
| `DevOps/README.md` | Visão geral do processo de DevOps, da mudança no código até o servidor |
| `DevOps/deploy/README.md` | Instalação, troca e volta de versão, carga e recuperação da API |
| `DevOps/database/README.md` | Migrations, backup, restauração e recuperação de carga |
| `DevOps/monitoring/README.md` | Stack de monitoramento, painéis e problemas conhecidos |
| `DevOps/ci/README.md`, `DevOps/tests/README.md`, `DevOps/qa/README.md` | CI, testes e controle de qualidade |
| `Requirements/` | Requisitos funcionais e não funcionais |
| `Scrum/acceptance-criteria.md` | O que cada funcionalidade precisa cumprir |

No API5-Backend: `deploy/` (scripts de instalação e o `README.md` deles) e `observability/` (scripts do monitoramento e `artifacts.json` com as versões fixadas).
