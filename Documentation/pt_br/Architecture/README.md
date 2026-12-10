# Arquitetura

Esta documentação descreve a arquitetura do Ratio: as partes que compõem o sistema, onde cada uma
roda, como os dados vão das fontes públicas até a tela do usuário e por que o sistema foi construído
assim. É o ponto de partida para quem passa a trabalhar no projeto.

O conteúdo segue os níveis do modelo C4, do contexto do sistema até as camadas de cada repositório,
e registra as decisões de arquitetura no formato ADR. Os assuntos que já têm documentação própria,
como o ETL e o deploy, aparecem resumidos, com o link para a doc completa.

Veja a versão em inglês [aqui](../../Architecture/README.md).

| | |
| --- | --- |
| Repositórios | [API-5](https://github.com/Concord-API/API-5) (documentação), [API5-Backend](https://github.com/Concord-API/API5-Backend), [API5-Frontend](https://github.com/Concord-API/API5-Frontend), [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) |
| Base | modelo C4 (Brown) para os níveis de zoom e ADR (Nygard) para as decisões |
| Atualizada em | 09/12/2026, conferida na `main` dos quatro repositórios |

## Sumário
- [1. O que é o Ratio](#1-o-que-é-o-ratio)
- [2. Contexto](#2-contexto)
- [3. Contêineres](#3-contêineres)
  - [O caminho dos dados](#o-caminho-dos-dados)
  - [O caminho de uma consulta](#o-caminho-de-uma-consulta)
- [4. Por dentro de cada repositório](#4-por-dentro-de-cada-repositório)
  - [API5-Backend](#api5-backend)
  - [API5-Frontend](#api5-frontend)
  - [API5-Pipeline](#api5-pipeline)
  - [Onde mexer para cada tipo de mudança](#onde-mexer-para-cada-tipo-de-mudança)
- [5. Decisões de arquitetura](#5-decisões-de-arquitetura)
- [6. Como o código chega no cliente](#6-como-o-código-chega-no-cliente)
- [7. Por onde começar](#7-por-onde-começar)
  - [Ordem de leitura](#ordem-de-leitura)
  - [Rodar na própria máquina](#rodar-na-própria-máquina)
- [8. Glossário do domínio](#8-glossário-do-domínio)
- [Referências bibliográficas](#referências-bibliográficas)

## 1. O que é o Ratio

O Ratio responde a uma pergunta de advogados e juízes: **como os tribunais estão decidindo sobre
este tema?** A pessoa descreve o caso com as próprias palavras e recebe os temas jurídicos
relacionados, ordenados pela força do entendimento. Cada tema mostra quanto é acolhido, em quais
tribunais e câmaras, como evoluiu ano a ano, quais processos e acórdãos estão por trás dos números,
quais precedentes vinculam os tribunais e que doutrina citar.

Três regras do produto atravessam a arquitetura inteira:

- **Todo número é rastreável.** Cada número mostra a fonte e a data de extração, e nenhum é
  calculado no escuro ou inventado.
- **O que não existe é explicado.** Quando falta dado, a tela diz o que falta e por quê, em vez de
  mostrar um campo vazio ou um valor plausível.
- **Só matéria cível,** de TJSP, TJRJ, TJMG, STJ e STF. Processo penal não entra na base.

O backlog, os critérios de aceitação e os requisitos estão no [README](../README.md) e em
[Requisitos](../Requirements/functional-requirements.md).

## 2. Contexto

O primeiro nível do C4 mostra o Ratio como uma caixa só, com as pessoas e os sistemas com que ele
conversa.

```mermaid
flowchart TD
    U(["Usuário<br/>advogado ou juiz"]) -->|"pesquisa temas pelo navegador"| R["Ratio"]
    TI(["TI do cliente"]) -->|"instala versões, aplica cargas<br/>e acompanha o monitoramento"| R
    T(["Time Concord"]) -->|"desenvolve, gera as cargas<br/>e publica as versões"| R
    R -->|"coleta processos, precedentes,<br/>acórdãos e doutrina"| F["Fontes públicas<br/>DataJud, dados abertos do STJ,<br/>e-SAJ do TJSP, DOAJ, SciELO, OAI-PMH"]
    R -->|"código, CI e releases"| GH["GitHub"]
```

| Quem ou o quê | Papel |
| --- | --- |
| Usuário | Pesquisa temas e lê os números. Só consulta: o Ratio não tem cadastro nem tela que grava dados |
| TI do cliente | Roda tudo no servidor do cliente: a instalação, a troca de versão, a aplicação da carga e o monitoramento |
| Time Concord | Desenvolve o sistema, roda a coleta do nosso lado e entrega versões e cargas. Não acessa o servidor do cliente |
| Fontes públicas | De onde vêm os dados. O [DataJud](https://datajud-wiki.cnj.jus.br/) do CNJ é a única fonte de decisões que contam nas métricas; as outras trazem precedentes, acórdãos, dados do processo e doutrina. A lista completa está na [doc do ETL](../Data/etl-documentation.md#2-fontes-de-dados-extract) |
| GitHub | Guarda o código dos quatro repositórios, roda o CI e publica as releases da API, do site e da carga |

## 3. Contêineres

O segundo nível do C4 abre a caixa do Ratio. Um contêiner, no C4, é qualquer coisa que roda ou guarda
dados por conta própria: um site, uma API, um banco, um programa de linha de comando.

```mermaid
flowchart TD
    F["Fontes públicas"] --> P

    subgraph TIME["Do lado do time"]
        P["Pipeline<br/>Python 3.12"] --> BC[("Banco de carga<br/>PostgreSQL 16<br/>raw, staging, etl, dw")]
    end

    P -->|"arquivo de carga"| GH["GitHub Releases"]
    CI["GitHub Actions"] -->|"zips da API e do site"| GH
    GH -->|"máquina secundária grava<br/>na pasta ratio-entrada"| SRV

    subgraph SRV["Servidor do cliente: Windows Server"]
        IIS["IIS<br/>site React e proxy reverso"] -->|"/api e /health"| API["API .NET 10<br/>serviços RatioApi-A e RatioApi-B"]
        API -->|"lê o dw e aplica as<br/>migrations ao subir"| DB[("PostgreSQL 16<br/>dw e migrations")]
        API -.->|"métricas, logs e traces"| MON["Monitoramento<br/>Alloy, Prometheus, Loki,<br/>Tempo e Grafana"]
    end

    N(["Navegador do usuário"]) --> IIS
```

| Contêiner | Onde roda | O que faz | Repositório |
| --- | --- | --- | --- |
| Site | IIS do servidor do cliente | Páginas em React, só arquivos estáticos. Chama a API pelo mesmo endereço do site, em `/api` | [API5-Frontend](https://github.com/Concord-API/API5-Frontend) |
| IIS | Servidor do cliente, porta 80 | Serve o site e repassa `/api/*` e `/health*` para a API (URL Rewrite e ARR). Publica o Grafana em `/monitoramento/` | regras em [`deploy/web.config`](https://github.com/Concord-API/API5-Backend/blob/main/deploy/web.config) do API5-Backend |
| API | Servidor do cliente, como serviço do Windows, só em `127.0.0.1` | Responde às consultas do site lendo o `dw`. Ao subir, aplica as migrations do banco. Existem dois serviços, um por slot da troca de versão | [API5-Backend](https://github.com/Concord-API/API5-Backend) |
| Banco do cliente | PostgreSQL 16 fornecido pelo cliente | Guarda o `dw`, que é o modelo dimensional com fato, dimensões e views materializadas, e o journal `migrations.schema_versions` | estrutura nas migrations do API5-Backend |
| Monitoramento | Servidor do cliente | O Alloy recebe a telemetria da API e coleta Windows, IIS e PostgreSQL. Prometheus guarda métricas, Loki guarda logs, Tempo guarda traces e o Grafana mostra tudo | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) do API5-Backend |
| Pipeline | Máquina de quem do time roda a coleta | Coleta das fontes, transforma, monta o `dw` no banco de carga e exporta o arquivo de carga | [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) |
| Banco de carga | PostgreSQL 16 do time | Banco de trabalho do Pipeline: `raw` (o que veio das fontes), `staging` (achatado), `etl` (registro dos temas) e o `dw` montado. Só o `dw` segue para o cliente | — |
| GitHub | Nuvem | Repositórios, CI (GitHub Actions) e releases: `ratio-api-<tag>-win-x64.zip`, `ratio-web-<tag>.zip` e a carga `load-<data>-<versão do schema>` | os quatro |

Quem cuida de cada parte da operação está na [doc do DevOps](../DevOps/README.md#frentes).

### O caminho dos dados

Os dados não chegam ao cliente por uma conexão entre bancos. Eles viajam como **um arquivo de
carga**, gerado do nosso lado e aplicado pela TI do cliente.

1. **Coleta.** O Pipeline baixa das fontes e grava o conteúdo como veio no schema `raw` do banco de
   carga. Coletar de novo nunca duplica.
2. **Transformação.** O Pipeline achata os processos em `staging`, monta dimensões, fato e pontes no
   `dw`, agrupa assuntos em temas, liga doutrina, precedentes e acórdãos aos temas, gera as frases
   de cada tema e confere a integridade. Qualquer falha numa trava de integridade para a carga.
3. **Exportação.** O Pipeline escreve o `ratio-load.sql` e um manifesto. O arquivo só funciona num
   banco que está na mesma versão de schema para a qual foi gerado.
4. **Publicação.** `python -m pipeline.publish` cria a release `load-AAAAMMDD-V0NN` no API5-Pipeline,
   com o zip e o hash.
5. **Aplicação.** No servidor, a TI roda o arquivo com `psql`. Numa transação só, ele apaga o `dw`
   inteiro, grava os dados novos e atualiza as views materializadas. Se algo falha, o banco fica com
   os dados anteriores.
6. **Leitura.** A API lê o `dw` e devolve JSON ao site.

Os detalhes de cada passo estão na [doc do ETL](../Data/etl-documentation.md#4-carga-dos-dados-load),
e o modelo do `dw` está no [modelo dimensional](../../Data/dimensional-model.svg).

### O caminho de uma consulta

Exemplo: a busca por "plano de saúde negou cirurgia".

1. O site chama `GET /api/themes?q=plano de saúde negou cirurgia`, no mesmo endereço em que foi
   aberto.
2. O IIS repassa a chamada para a API do slot ativo, em `127.0.0.1`.
3. O `ThemesController` valida os parâmetros e pede os temas ao `IThemeSearchReader`.
4. O leitor, na Infrastructure, chama a função `dw.search_themes` do banco com Dapper. A busca usa o
   texto em português, sem acento, com sinônimos, e ordena pela força do entendimento.
5. A API acrescenta o que não vem do banco, como o escopo declarado, e devolve JSON.
6. O site confere o formato da resposta com um schema `zod` e desenha a lista.

A página de um tema faz o mesmo caminho com `GET /api/themes/{key}` e com uma chamada por bloco:
`/panels`, `/cases`, `/precedents`, `/rulings` e `/export` (CSV). Os dados de um processo vêm de
`GET /api/cases/{number}`. Todas as rotas são `GET`.

## 4. Por dentro de cada repositório

O terceiro nível do C4 abre cada contêiner. Aqui ele fica no nível das pastas e das camadas, que é o
que se precisa para saber onde mexer.

### API5-Backend

.NET 10 (SDK fixado em [`global.json`](https://github.com/Concord-API/API5-Backend/blob/main/global.json)),
C#, Dapper e Npgsql para ler o banco, DbUp para as migrations, Serilog para os logs e OpenTelemetry
para métricas e traces. A solução está em
[`Ratio/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio) e segue camadas, com a
dependência sempre apontando para dentro:

```mermaid
flowchart TD
    API["Ratio.Api<br/>controllers, hosting, observabilidade"] --> APP["Ratio.Application<br/>contratos e regras sem banco"]
    API --> INF["Ratio.Infrastructure<br/>leitores Dapper e migrations"]
    INF --> APP
    APP --> DOM["Ratio.Domain"]
```

| Projeto | O que tem | Pastas principais |
| --- | --- | --- |
| `Ratio.Api` | A porta de entrada HTTP. Valida os parâmetros e responde erros em português no formato ProblemDetails. Configura CORS só para `GET`, roda como serviço do Windows, aplica as migrations ao subir (`DatabaseMigrationService`) e envia logs, métricas e traces | `Controllers/`, `Hosting/`, `Observability/` |
| `Ratio.Application` | Os contratos de leitura (`I*Reader`) e os registros que a API devolve. Também as regras que não dependem do banco: blocos de dado indisponível, divergência de câmara, citação, escopo declarado e o CSV de exportação | `Abstractions/`, `Unavailable/`, `Panels/`, `Citations/`, `Coverage/`, `Cases/` |
| `Ratio.Infrastructure` | Implementa os leitores com SQL sobre o `dw`. Guarda em cache o que só muda com uma carga nova: a API confere a data da carga publicada a cada 60 s e descarta o cache quando ela muda. Também tem o `DatabaseMigrator` (DbUp) e os scripts `V0NN__*.sql` | `Persistence/`, `Migrations/Scripts/` |
| `Ratio.Domain` | Existe na solução, mas hoje está vazio. As regras ficam em `Ratio.Application` e, as que dependem dos dados, no banco | — |

O resto do repositório:

| Pasta | O que tem | Doc |
| --- | --- | --- |
| `Ratio/*.Tests`, `Ratio/Ratio.Api.IntegrationTests` | Testes de unidade (xUnit e Moq) e de integração contra um PostgreSQL real em contêiner (Testcontainers) | [Testes](../DevOps/tests/README.md) |
| `acceptance/` | `sample-load.sql`, a carga de amostra escrita à mão, e o teste de carga com k6 | [CI](../DevOps/ci/README.md), [Monitoramento](../DevOps/monitoring/README.md) |
| `deploy/` | Os scripts de envio, instalação e volta de versão, e o modelo do `web.config` do IIS | [Deploy](../DevOps/deploy/README.md) |
| `observability/` | Os scripts e as configurações da stack de monitoramento | [Monitoramento](../DevOps/monitoring/README.md) |

Boa parte da lógica do produto está no banco, não no C#. A busca (`dw.search_themes`,
`dw.top_themes`), o score de força e os números por tribunal, câmara, ano e instância são funções e
views materializadas criadas pelas migrations. A API lê esses resultados prontos e monta a resposta.
A [decisão 4](#4-o-cálculo-pesado-fica-pronto-no-banco) explica o motivo.

### API5-Frontend

React 19, TypeScript, Vite, TanStack Router para as rotas, TanStack Query para as chamadas à API,
`zod` para conferir cada resposta, Tailwind e componentes shadcn/ui. É um monorepo com npm
workspaces e Turborepo, em [`ratio/`](https://github.com/Concord-API/API5-Frontend/tree/main/ratio):

| Pasta | O que tem |
| --- | --- |
| `apps/web` | O site |
| `packages/ui` | Os componentes de base (shadcn/ui), importados como `@workspace/ui` |

Dentro de [`apps/web/src`](https://github.com/Concord-API/API5-Frontend/tree/main/ratio/apps/web/src):

| Pasta | O que tem |
| --- | --- |
| `routes/` | Um arquivo por endereço: `/` (início e busca), `/busca` (resultados), `/tema/$key` (página do tema, com as abas `resumo` e `base`), `/processo/$numero` (dados do processo) e `/limitacoes`. A árvore de rotas `routeTree.gen.ts` é gerada pelo plugin do Vite e não se edita à mão |
| `features/` | As telas, por assunto: `search`, `results`, `theme`, `case` e `limitations` |
| `api/` | Um arquivo por recurso da API, com a chamada e o schema `zod` da resposta. Se a API mudar o formato, a tela falha com erro em vez de mostrar dado errado |
| `components/` | Peças usadas em mais de uma tela, como a proveniência, a frase de escopo, o estado vazio e a figura |
| `lib/` | Formatação e utilitários |

Os testes ficam ao lado de cada arquivo (`*.test.tsx`), com Vitest, Testing Library e MSW. O
`themes.contract.test.ts` roda contra uma API real e confere que o contrato bate dos dois lados.

### API5-Pipeline

Python 3.12, `psycopg2`, `requests`, e `sentence-transformers` com `scikit-learn` para os
embeddings, que rodam localmente em CPU. O código está em
[`pipeline/`](https://github.com/Concord-API/API5-Pipeline/tree/main/pipeline), em módulos soltos
agrupados pelo prefixo:

| Módulos | O que fazem |
| --- | --- |
| `harvest*.py`, `datajud.py`, `esaj_tjsp.py`, `stj_*.py`, `doaj.py`, `scielo.py`, `oai.py` | Coleta. Cada fonte tem um comando próprio; `python -m pipeline` coleta o DataJud e roda o resto |
| `transform.py`, `staging*.py`, `raw_schema.py` | Achatamento do `raw` para o `staging` |
| `dw_*.py` | Montagem das dimensões, do fato e das pontes do `dw` |
| `theme_*.py`, `*_link.py`, `strength_config.py`, `search_synonym.py` | Temas, ligações por embeddings, configurações do score e sinônimos da busca |
| `integrity.py` | As travas que impedem uma carga inconsistente |
| `load_file.py`, `publish.py`, `sample.py` | Exportação do arquivo de carga, publicação da release e a carga de amostra |
| `run.py`, `__main__.py` | A ordem de execução |

Os dados de configuração, como a TPU, os grupos de temas, os sinônimos e as fontes de doutrina,
ficam em `pipeline/data/`. O `tests/fixtures/dw_schema.sql` é uma cópia do schema do `dw` para os
testes, e o CI avisa quando ela diverge das migrations da API.

### Onde mexer para cada tipo de mudança

| Quero... | Onde mexer | Leia antes |
| --- | --- | --- |
| Mudar um texto ou um bloco de uma tela | Frontend, `src/features/<tela>` | — |
| Criar uma página | Frontend, `src/routes` e `src/features`, e `src/api` se ela chama a API | — |
| Mostrar um dado que já está no `dw` | Backend: contrato em `Ratio.Application/Abstractions`, leitor em `Ratio.Infrastructure/Persistence`, registro em `DependencyInjection.cs` e controller em `Ratio.Api/Controllers`. Frontend: `src/api` com o schema `zod` | [Testes](../DevOps/tests/README.md) |
| Mudar uma regra de exibição que não depende do banco, como a mensagem de dado indisponível ou a citação | Backend, `Ratio.Application` | — |
| Mudar um cálculo: percentual, score ou agregação | Backend: uma migration nova, nunca editar uma antiga. Pipeline: atualizar a cópia do schema e gerar uma carga na versão nova | [Banco de dados](../DevOps/database/README.md), [ETL](../Data/etl-documentation.md) |
| Trazer um dado novo de uma fonte | Pipeline: coletor e montagem no `dw`. Backend: migration para a tabela nova | [ETL](../Data/etl-documentation.md), [Banco de dados](../DevOps/database/README.md) |
| Mudar a instalação no servidor | Backend, `deploy/` | [Deploy](../DevOps/deploy/README.md) |
| Mudar o que é monitorado | Backend, `observability/` e `Ratio.Api/Observability` | [Monitoramento](../DevOps/monitoring/README.md) |
| Mudar o CI | `.github/workflows/` do repositório | [CI](../DevOps/ci/README.md) |

## 5. Decisões de arquitetura

Cada decisão segue o formato ADR: o contexto, a decisão e as consequências. Os detalhes estão na doc
indicada em cada uma.

### 1. O Ratio roda no servidor do cliente, em Windows

- **Contexto:** o cliente roda Windows Server e os dados ficam na rede dele. O time não acessa esse
  servidor: só grava numa pasta compartilhada a partir de uma máquina secundária.
- **Decisão:** instalação local (on-premise). O IIS serve o site e faz o proxy reverso, a API roda
  como serviço do Windows, publicada para `win-x64`, e a instalação é feita por scripts PowerShell
  que a TI do cliente executa.
- **Consequências:** nada depende de nuvem para funcionar. Toda versão é entregue como arquivo e
  instalada por pessoas, e por isso os scripts conferem, ensaiam e desfazem sozinhos. O CI testa a
  instalação num Windows com IIS antes da `main`.
- **Detalhes:** [Deploy](../DevOps/deploy/README.md), [CI](../DevOps/ci/README.md).

### 2. Os dados são preparados do nosso lado e chegam como um arquivo de carga

- **Contexto:** a coleta precisa de internet, da chave do DataJud, de Python e de horas de execução,
  e algumas fontes bloqueiam acesso automatizado. O servidor do cliente só precisa servir consultas.
- **Decisão:** o Pipeline roda do lado do time, num banco de carga próprio, e entrega um arquivo SQL
  que substitui o `dw` inteiro numa transação.
- **Consequências:** o servidor do cliente não tem Python nem acesso às fontes. Atualizar os dados é
  aplicar uma carga nova, e não existe atualização parcial. Uma carga que falha no meio não deixa o
  banco pela metade.
- **Detalhes:** [ETL](../Data/etl-documentation.md#4-carga-dos-dados-load).

### 3. A API é dona da estrutura do banco

- **Contexto:** o Backend e o Pipeline usam o mesmo `dw`. Se os dois criassem tabelas, a estrutura
  poderia divergir sem ninguém perceber.
- **Decisão:** só as migrations da API criam e mudam o `dw`. A API as aplica ao subir, com DbUp, e
  registra cada uma em `migrations.schema_versions`.
- **Consequências:** o Pipeline se recusa a rodar se o `dw` não existe. A carga traz uma trava que a
  recusa num banco de outra versão. Toda mudança de estrutura passa por uma migration nova, e o
  Pipeline precisa gerar uma carga na versão nova.
- **Detalhes:** [Banco de dados](../DevOps/database/README.md).

### 4. O cálculo pesado fica pronto no banco

- **Contexto:** os números só mudam quando entra uma carga nova, e a busca precisa responder rápido.
- **Decisão:** os agregados (score, tribunal, câmara, ano, instância, proveniência) são views
  materializadas, atualizadas no fim de cada carga. A busca é uma função SQL com o texto em
  português, sem acento e com sinônimos. A API lê os resultados prontos e guarda em cache até a
  próxima carga.
- **Consequências:** a API é fina e a consulta é rápida. Por outro lado, mudar um cálculo exige uma
  migration nova e uma carga nova, e a regra fica em SQL, não em C#.
- **Detalhes:** [ETL](../Data/etl-documentation.md#modelo-de-destino), [Banco de dados](../DevOps/database/README.md).

### 5. Banco PostgreSQL 16

- **Contexto:** o produto é uma busca em texto jurídico em português com números pré-calculados.
- **Decisão:** PostgreSQL 16, com collation ICU `pt-BR` e as extensões `unaccent` e `pg_trgm`.
- **Consequências:** a busca usa o full-text em português e a semelhança por trigramas do próprio
  banco, sem um motor de busca à parte. O cliente precisa fornecer o PostgreSQL 16 com essas
  extensões criadas por um superusuário, porque nenhuma migration as cria.
- **Detalhes:** [Banco de dados](../DevOps/database/README.md).

### 6. A API só lê e fica atrás do IIS

- **Contexto:** o usuário só consulta, e a API não precisa ser vista de fora do servidor.
- **Decisão:** todas as rotas são `GET` e a API escuta só em `127.0.0.1`. O site chega nela pelo
  proxy do IIS, no mesmo endereço, e por isso não há CORS em produção.
- **Consequências:** não há login nem dado do usuário guardado. Uma funcionalidade que grave dados
  exige rever essa decisão, a segurança e o banco.
- **Detalhes:** [Deploy](../DevOps/deploy/README.md).

### 7. Troca de versão sem tirar o sistema do ar

- **Contexto:** uma atualização não pode deixar o usuário sem resposta, e uma versão ruim precisa
  voltar rápido.
- **Decisão:** dois serviços da API, `RatioApi-A` e `RatioApi-B`. A versão nova sobe no slot livre,
  é conferida pelo `/health` e pelo `/health/ready`, e só então o IIS passa a apontar para ela
  (blue-green).
- **Consequências:** voltar uma versão é apontar de novo para o slot anterior. O servidor guarda duas
  versões instaladas ao mesmo tempo.
- **Detalhes:** [Deploy](../DevOps/deploy/README.md).

### 8. Monitoramento com OpenTelemetry e stack local

- **Contexto:** o time não acessa o servidor, então a TI do cliente precisa ver sozinha se o sistema
  está saudável.
- **Decisão:** a API emite métricas, logs e traces no padrão OpenTelemetry. O Alloy recebe e coleta
  o resto, e Prometheus, Loki, Tempo e Grafana rodam no próprio servidor.
- **Consequências:** nenhum dado de monitoramento sai do cliente. A stack é instalada e atualizada
  por scripts próprios, depois do primeiro deploy.
- **Detalhes:** [Monitoramento](../DevOps/monitoring/README.md).

### 9. Nenhum número vem de IA generativa

- **Contexto:** a regra do produto é que todo número seja rastreável até a fonte.
- **Decisão:** nenhum modelo de linguagem é chamado na carga nem na consulta. As frases de cada tema
  são montadas por template, com números do `dw`. Os embeddings, gerados localmente pelo Pipeline,
  servem só para ligar doutrina, precedentes e acórdãos aos temas, e cada ligação guarda a
  similaridade e o método.
- **Consequências:** toda frase e todo número podem ser conferidos no banco. O texto dos temas é
  mais simples do que um texto gerado.
- **Detalhes:** [ETL](../Data/etl-documentation.md#36-configurações-sinônimos-e-narrativas).

## 6. Como o código chega no cliente

Em resumo:

1. Cada task tem uma branch, que entra por PR na branch da user story (`usX`) ou na `us0`. A user
   story entra na `main` por PR, com os checks do CI e a revisão.
2. No merge na `main`, os workflows `Backend Release` e `Frontend Release` publicam os zips com o
   hash. O Pipeline publica a carga como release `load-...`.
3. Na máquina secundária, o time grava os arquivos na pasta `ratio-entrada` do servidor.
4. No servidor, a TI do cliente roda o instalador, aplica a carga e acompanha o monitoramento.

O processo inteiro, da necessidade do cliente até o servidor, está na [doc do DevOps](../DevOps/README.md),
com uma doc por frente. As regras de branch, commit e release estão em
[Como contribuir](../README.md#como-contribuir).

## 7. Por onde começar

### Ordem de leitura

1. Esta doc.
2. O [README](../README.md): o problema, as funcionalidades e o backlog.
3. Os [critérios de aceitação](../Scrum/acceptance-criteria.md) e os
   [requisitos funcionais](../Requirements/functional-requirements.md) e
   [não funcionais](../Requirements/non-functional-requirements.md).
4. A [doc do ETL](../Data/etl-documentation.md) e o [modelo dimensional](../../Data/dimensional-model.svg):
   de onde vem cada número.
5. A [doc do DevOps](../DevOps/README.md), começando pela [CI](../DevOps/ci/README.md) e pelos
   [Testes](../DevOps/tests/README.md): o que roda em cada PR.
6. Como o time trabalha: [modelo de tasks](../Scrum/task-model.md), [DoR](../Scrum/definition-of-ready.md)
   e [DoD](../Scrum/definition-of-done.md).

### Rodar na própria máquina

**Antes de começar:**

- .NET SDK 10 (a versão exata está no `global.json` do Backend).
- Node.js 24 e npm 11 (as versões estão no `package.json` do Frontend).
- Python 3.12, para o Pipeline.
- Docker, para o PostgreSQL 16. Um PostgreSQL 16 instalado também serve.

**1. Banco.** Crie um PostgreSQL 16 com a collation ICU `pt-BR` e as duas extensões:

```bash
docker run -d --name ratio-pg -e POSTGRES_PASSWORD=<senha local> -e POSTGRES_DB=ratio -e POSTGRES_INITDB_ARGS="--locale-provider=icu --icu-locale=pt-BR --encoding=UTF8 --locale=C.utf8" -p 5432:5432 postgres:16
```

```bash
docker exec ratio-pg psql -U postgres -d ratio -c "CREATE EXTENSION IF NOT EXISTS unaccent; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

**2. API.** Na pasta `Ratio/` do API5-Backend, suba a API apontando para esse banco:

```bash
ConnectionStrings__Ratio="Host=127.0.0.1;Port=5432;Database=ratio;Username=postgres;Password=<senha local>" dotnet run --project Ratio.Api
```

Ao subir, a API aplica as migrations e cria o `dw`. Confira em `http://127.0.0.1:5000/health`, que
responde `200`, e no Swagger em `http://127.0.0.1:5000/swagger`. Em `/health/ready` ela ainda diz
que não há carga.

**3. Dados de exemplo.** Com a API já tendo criado o `dw`, aplique a carga de amostra do Backend, na
raiz do API5-Backend:

```bash
docker exec -i ratio-pg psql -U postgres -d ratio -v ON_ERROR_STOP=1 < acceptance/sample-load.sql
```

Em até 60 s, o `/health/ready` passa a responder que a carga está pronta e `/api/themes` devolve os
temas da amostra.

**4. Site.** Na pasta `ratio/` do API5-Frontend:

```bash
npm ci
```

```bash
echo "VITE_API_URL=http://127.0.0.1:5000" > apps/web/.env.local
```

```bash
npm run dev
```

Abra `http://localhost:5173`. Em desenvolvimento, a API aceita chamadas dessa origem
(`appsettings.Development.json`).

**5. Pipeline, só se for mexer na carga.** Na raiz do API5-Pipeline:

```bash
python3.12 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Preencha o `DATABASE_URL` com um banco de carga que a API já tenha migrado (repita os passos 1 e 2
com outro banco). O `python -m pipeline.sample` gera uma carga a partir dos dados de exemplo do
próprio Pipeline, sem acessar as fontes. Para coletar de verdade, é preciso a `DATAJUD_API_KEY`;
os comandos estão na [doc do ETL](../Data/etl-documentation.md#7-agendamento-e-automatização).

## 8. Glossário do domínio

O código usa os termos em inglês; a tela, em português. A tabela traz os dois.

| Termo | No código | O que é |
| --- | --- | --- |
| Tema | `theme`, `dim_theme` | O que o usuário pesquisa e o Ratio mostra: um ou mais assuntos da TPU agrupados como uma tese. A `theme_key` não muda entre cargas. Não confundir com tema repetitivo |
| Assunto | `subject`, `dim_subject` | A classificação oficial do que o processo trata, na TPU |
| TPU | `tpu.json` | Tabelas Processuais Unificadas do CNJ: as listas oficiais de classes, assuntos e movimentações |
| DataJud | `datajud.py` | A base pública do CNJ com os dados e as movimentações dos processos. É a fonte das métricas |
| Processo | `dim_case` | Um caso na Justiça, identificado pelo número no formato `NNNNNNN-DD.AAAA.J.TR.OOOO` |
| Movimentação | `fact_case_event`, `dim_movement` | Cada registro do andamento de um processo. O resultado de um julgamento só aparece como movimentação, e só os códigos conferidos contam na métrica |
| Procedência, improcedência | `Granted`, `Denied`, `pretensao_autor` | O resultado do pedido de quem entrou com a ação |
| Provimento, não provimento | `Granted`, `Denied`, `pretensao_recorrente` | O resultado de um recurso, ou seja, do pedido de quem recorreu |
| Polaridade | `polarity` | De quem é o pedido que foi acolhido: do autor ou de quem recorreu. As duas não se somam no mesmo percentual |
| Julgado | `judged` | Processo com um resultado que conta na métrica |
| Grau, instância | `level`: `first`, `second`, `superior` | Primeiro grau (juiz), segundo grau (o tribunal de justiça) e tribunal superior (STJ e STF) |
| Órgão julgador | `judging_body`, `dim_judging_body` | Quem decidiu: uma vara, uma câmara do tribunal de justiça, uma turma ou seção do STJ |
| Câmara divergente | `PanelDivergence` | Câmara cujo percentual fica a 20 pontos ou mais do próprio tribunal, com pelo menos 5 julgados |
| Força do entendimento | `strength`, `theme_strength` | O score de 0 a 100 que diz o quanto o entendimento está assentado. Vem com o grau Consolidada, Dominante, Em formação ou Divergente, e só é graduado a partir de 10 julgados |
| Precedente qualificado | `precedent`, `dim_precedent` | Decisão que vincula os tribunais: súmula, tema repetitivo, IRDR, IAC ou repercussão geral. Hoje a base tem os temas repetitivos do STJ |
| Tema repetitivo | `stj_precedents.py` | Precedente do STJ julgado em recurso repetitivo, com uma tese que os outros tribunais seguem |
| Acórdão, ementa | `ruling`, `dim_ruling` | A decisão de um colegiado e o resumo publicado dela |
| Doutrina | `doctrine`, `dim_doctrine` | Artigos acadêmicos de direito, ligados aos temas para o usuário saber o que citar |
| Amostra | `theme_case_sample` | Os processos mostrados como base auditável de um tema |
| Proveniência | `provenance`, `data_provenance` | A fonte e a data de extração de cada número |
| Escopo | `scope` | Os tribunais que a base cobre, dito em toda tela com números |
| Carga | `load_file.py`, `ratio-load.sql` | O arquivo que substitui todo o `dw` no banco do cliente |
| Versão do schema | `V0NN`, `migrations.schema_versions` | A última migration aplicada. Uma carga só entra num banco nessa mesma versão |
| Slot | `RatioApi-A`, `RatioApi-B` | Cada uma das duas instalações da API usadas na troca de versão |

## Referências bibliográficas

- BROWN, Simon. **The C4 model for visualising software architecture**. Disponível em:
  <https://c4model.com/>.
- NYGARD, Michael. **Documenting Architecture Decisions**. Cognitect, 15 nov. 2011. Disponível em:
  <https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions>.
