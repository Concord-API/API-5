# Testes

A frente de Testes garante que a API do Ratio responde certo pelo HTTP, com os dados de verdade:
cada PR de task roda a API contra um PostgreSQL descartável com a carga de amostra e confere os
números exatos da busca, do detalhe e dos painéis. O smoke de ponta a ponta abre a tela num
navegador e faz o caminho do usuário, da busca ao detalhe do tema.

Veja a versão em inglês [aqui](../../../DevOps/tests/README.md).

| | |
| --- | --- |
| Construída por | `vp-p` |
| Repositórios | [API5-Backend](https://github.com/Concord-API/API5-Backend): testes da API em [`Ratio/Ratio.Api.IntegrationTests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests) e [`Ratio/Ratio.Api.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.Tests); [API5-Frontend](https://github.com/Concord-API/API5-Frontend): smoke em [`ratio/apps/web/e2e/`](https://github.com/Concord-API/API5-Frontend/tree/us0/ratio/apps/web/e2e) |
| Tasks | [DVP-36](https://github.com/Concord-API/API-5/issues/289), [DVP-37](https://github.com/Concord-API/API-5/issues/290), [DVP-38](https://github.com/Concord-API/API-5/issues/291), [DVP-14](https://github.com/Concord-API/API-5/issues/183), [DVP-39](https://github.com/Concord-API/API-5/issues/292) |
| Atualizada em | 04/12/2026 |

## Visão geral

A frente tem três partes:

1. **`Ratio.Api.IntegrationTests`:** a API sobe em memória contra um PostgreSQL 16 descartável,
   aplica as próprias migrations e lê a carga de amostra `acceptance/sample-load.sql`. Nenhuma
   parte é substituída: o teste passa pelo controller, pela aplicação, pelo leitor Dapper e pelo
   banco. Pega erro de SQL, de view e de mapeamento.
2. **`Ratio.Api.Tests`:** a API sobe em memória com os leitores de banco substituídos por Moq.
   Testa o comportamento da API a partir do que o leitor devolve: status, corpo JSON, validação,
   erros e observabilidade. Não precisa de banco nem de Docker.
3. **Smoke de ponta a ponta (DVP-14):** um teste Playwright que abre o Ratio no navegador e faz
   busca → lista → detalhe → troca de aba, contra a API e o frontend servidos pelo IIS.

Onde cada parte entra no caminho do código:

- **PR de task para a `us*`:** o `Backend CI` roda o `Ratio.Api.Tests` no job `Backend checks` e
  o `Ratio.Api.IntegrationTests` no job `Database checks`. Os dois jobs são exigidos pelo ruleset
  da `us*`: um teste vermelho bloqueia o merge.
- **PR `us*` → `main` e push na `main`:** os mesmos jobs rodam de novo, e a cobertura deles
  alimenta o `Backend quality` (Sonar).
- **Push na `us*`:** o `Acceptance` do Backend e o do Frontend rodam o smoke, depois das
  checagens por HTTP e do teste de contrato.
- **Homologação:** o mesmo smoke roda à mão, de uma máquina que alcance o servidor
  ([Rodar o smoke](#rodar-o-smoke-contra-a-homologação-ou-local)).

Com quem a frente conversa:

- **[CI](../ci/README.md) (`victorgsnogueira`):** dona do `ci.yml`, do `acceptance.yml`, do k6 e
  da `acceptance/sample-load.sql`. Esta frente acrescentou o passo `Run API integration tests with
  disposable PostgreSQL` ao job `Database checks` e, na DVP-14, os passos do smoke ao
  `acceptance.yml` dos dois repositórios.
- **BD (`JoaoBaranov`):** dona do job `Database checks` (DVP-15) e do `Ratio.Infrastructure.Tests`
  (migrations, upgrade e drift). Os testes desta frente dependem das migrations e do schema `dw`.
- **Frontend:** o smoke procura os elementos pelos textos e papéis de acessibilidade da tela (campo
  "Tema do caso", botão "Buscar", lista "Temas", abas "Resumo" e "Base analítica"). Mudar esses
  textos quebra o smoke.
- **[Deploy](../deploy/README.md) (`IsaacOliveiraSouza`):** o smoke contra a homologação precisa do
  servidor no ar, com a carga, e do endereço dele.
- **[Monitoramento](../monitoring/README.md) (`thiagosabreu`):** acrescentou testes de
  observabilidade ao `Ratio.Api.IntegrationTests` (`DatabaseTracesTests`,
  `WarehouseMetricsStartupTests`).
- **Outros autores de testes no `Ratio.Api.IntegrationTests`:** `RichardCordeiro`
  (`ThemeCitationTests`), `IsaacOliveiraSouza` (`ThemeExportControllerTests`) e `victorgsnogueira`
  (`CasesControllerTests`).

O que quebra se a frente parar:

- Uma mudança de SQL, de view ou de mapeamento que quebre um campo da busca, do detalhe ou dos
  painéis deixa de ser pega no PR da task. Ela só apareceria no `Acceptance`, que confere menos, ou
  na homologação.
- A subida da API contra um banco real (migrations na inicialização e leitura da carga) deixa de
  ser verificada a cada PR.
- Os testes que outras frentes já colocaram no `Ratio.Api.IntegrationTests` continuam rodando, mas
  sem dono para a fixture, a factory e a regra de onde cada teste vai.
- O smoke continua no `Acceptance`, mas sem dono para corrigir o teste quando a tela mudar.

## O que existe

### Testes da API

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `Ratio.Api.IntegrationTests` | [`API5-Backend/Ratio/Ratio.Api.IntegrationTests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests) | testes HTTP da API contra um PostgreSQL 16 descartável com a carga de amostra: 25 métodos, 30 casos |
| `Ratio.Api.IntegrationTests.csproj` | mesma pasta | referencia o `Ratio.Api`, o `Microsoft.AspNetCore.Mvc.Testing`, o `Testcontainers.PostgreSql` e o `OpenTelemetry.Exporter.InMemory`. Copia a `acceptance/sample-load.sql` para a pasta de saída do teste |
| `PostgresFixture` | [`PostgresFixture.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.IntegrationTests/PostgresFixture.cs) | sobe o contêiner `postgres:16` com collation ICU `pt-BR` e cria as extensões `pg_trgm` e `unaccent`. O `CreateDatabaseAsync()` cria um banco `ratio_<guid>` com as extensões e devolve a connection string |
| `RatioApiFactory` | [`RatioApiFactory.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.IntegrationTests/RatioApiFactory.cs) | `WebApplicationFactory<Program>` com a `ConnectionStrings:Ratio` apontando para o banco criado. O `LoadSampleAsync()` executa a carga de amostra nesse banco |
| `HealthControllerTests` | [`Controllers/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests/Controllers) | `/health/ready` antes e depois da carga (DVP-36) |
| `ThemesControllerTests` | mesma pasta | busca, lista e detalhe dos temas (DVP-37) |
| `ThemePanelsControllerTests` | mesma pasta | painéis (câmaras) de um tema (DVP-38) |
| `CasesControllerTests` | mesma pasta | `/api/cases/{number}` só com campos públicos e nada de processo em segredo (`victorgsnogueira`). Não usa a carga de amostra: insere os próprios dados |
| `ThemeCitationTests` | mesma pasta | citação do tema no detalhe (`RichardCordeiro`) |
| `ThemeExportControllerTests` | mesma pasta | exportação CSV igual à lista da tela (`IsaacOliveiraSouza`) |
| `DatabaseTracesTests` | [`Observability/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests/Observability) | spans do Npgsql dentro do span da requisição, sem senha e sem o texto da busca (`thiagosabreu`) |
| `WarehouseMetricsStartupTests` | mesma pasta | métricas do DW lidas só depois da migration (`thiagosabreu`) |
| `Ratio.Api.Tests` | [`API5-Backend/Ratio/Ratio.Api.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.Tests) | testes HTTP da API com os leitores substituídos por Moq: 152 casos |
| `ApiFactory` | [`ApiFactory.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.Tests/ApiFactory.cs) | `WebApplicationFactory<Program>` com um `Mock<...>` para cada leitor (`IThemeSearchReader`, `IThemeDetailReader`, `IPanelAlignmentReader` e os demais) e para o `IDatabaseMigrator`, com uma `ConnectionStrings:Ratio` fictícia |
| Carga de amostra | [`API5-Backend/acceptance/sample-load.sql`](https://github.com/Concord-API/API5-Backend/blob/main/acceptance/sample-load.sql) | 108 linhas de SQL escritas à mão: 3 temas (`Cobrança de dívida`, `Negativação após quitação`, `Juros abusivos em contrato bancário`) em TJSP, TJRJ e TJMG, e o `REFRESH` de 10 materialized views, numa transação. É a mesma do `Acceptance`. Pressupõe um banco recém-migrado: não tem `TRUNCATE` |

### Configuração e CI

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `Directory.Build.props` | [`API5-Backend/Ratio/Directory.Build.props`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Directory.Build.props) | em todo projeto com `IsTestProject`: `coverlet.collector`, `Microsoft.NET.Test.Sdk`, `Moq`, `xunit`, `xunit.runner.visualstudio` e o `using Xunit` |
| `Directory.Packages.props` | [`API5-Backend/Ratio/Directory.Packages.props`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Directory.Packages.props) | versões centrais: `xunit` 2.9.3, `Moq` 4.20.72, `Testcontainers.PostgreSql` 4.7.0, `Microsoft.AspNetCore.Mvc.Testing` 10.0.0, `coverlet.collector` 6.0.4 e `Microsoft.NET.Test.Sdk` 17.12.0 |
| `packages.lock.json` | em cada projeto de teste | dependências travadas: a CI restaura com `--locked-mode` |
| `coverage.runsettings` | [`API5-Backend/Ratio/coverage.runsettings`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/coverage.runsettings) | cobertura `XPlat code coverage` nos formatos `cobertura` e `opencover` |
| `global.json` | [`API5-Backend/global.json`](https://github.com/Concord-API/API5-Backend/blob/main/global.json) | SDK .NET `10.0.401` |
| Job `Backend checks`, passo `Run application tests` | [`API5-Backend/.github/workflows/ci.yml`](https://github.com/Concord-API/API5-Backend/blob/main/.github/workflows/ci.yml) | `dotnet test Ratio.slnx` com um filtro que exclui `Ratio.Infrastructure.Tests` e `Ratio.Api.IntegrationTests`: roda o `Ratio.Application.Tests` e o `Ratio.Api.Tests` |
| Job `Database checks`, passo `Run API integration tests with disposable PostgreSQL` | mesmo arquivo | `dotnet test` do `Ratio.Api.IntegrationTests`, depois do passo do `Ratio.Infrastructure.Tests` |
| Artefato `backend-test-results-<sha>` | `Backend CI`, job `Backend checks` | `.trx` e cobertura do `Ratio.Application.Tests` e do `Ratio.Api.Tests`, guardados por 14 dias |
| Artefato `backend-database-test-results-<sha>` | `Backend CI`, job `Database checks` | `.trx` e cobertura do `Ratio.Infrastructure.Tests` e do `Ratio.Api.IntegrationTests`, guardados por 14 dias |

### Smoke de ponta a ponta

Os arquivos do smoke estão na `us0` dos dois repositórios e vão para a `main` com os PRs
[Backend #216](https://github.com/Concord-API/API5-Backend/pull/216) e
[Frontend #141](https://github.com/Concord-API/API5-Frontend/pull/141).

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `smoke.spec.ts` | [`API5-Frontend/ratio/apps/web/e2e/smoke.spec.ts`](https://github.com/Concord-API/API5-Frontend/blob/us0/ratio/apps/web/e2e/smoke.spec.ts) | um teste Playwright, `goes from the search to the detail of a theme and switches its tabs`: busca → lista → detalhe → troca de aba |
| `playwright.config.ts` | [`API5-Frontend/ratio/apps/web/playwright.config.ts`](https://github.com/Concord-API/API5-Frontend/blob/us0/ratio/apps/web/playwright.config.ts) | endereço em `SMOKE_BASE_URL`; navegador em `SMOKE_BROWSER`, com o Edge (`msedge`) como padrão; `locale` `pt-BR`; 60 s por teste e 15 s por `expect`; uma nova tentativa quando `CI` está definida; relatório em `playwright-report/`; trace e screenshot só em falha, em `test-results/e2e/` |
| Script `test:smoke` | `API5-Frontend/ratio/apps/web/package.json` | roda o `playwright test` |
| `@playwright/test` 1.65.1 | `API5-Frontend/ratio/apps/web/package.json` | executor do smoke, em versão exata |
| Exclusões | `vite.config.ts`, `eslint.config.js`, `tsconfig.node.json` e `.gitignore` do `API5-Frontend` | o Vitest não roda `e2e/**`; ESLint e Git ignoram os relatórios; o `tsconfig.node.json` faz o typecheck do `e2e`. Fora de `src/`, o smoke não entra no Sonar nem na cobertura |
| Passo `Run the end-to-end smoke` | `.github/workflows/acceptance.yml` do Backend e do Frontend | `npm run test:smoke` com `SMOKE_BASE_URL=http://127.0.0.1:8080`, o IIS do runner |
| Passo `Upload the end-to-end smoke report` | mesmo arquivo | só em falha: artefato `smoke-report-<sha>` com o relatório e o trace, guardado por 14 dias |
| Gatilho do `Acceptance` no Frontend | `API5-Frontend/.github/workflows/acceptance.yml` | um PR para a `us*` que mexe em `ratio/apps/web/e2e/**` ou no `playwright.config.ts` também roda o `Acceptance` |

### Secrets e variáveis

- **Secrets:** nenhum. O `SONAR_TOKEN` é do job `Backend quality`, da frente de CI.
- **Testes da API:** a `ConnectionStrings:Ratio` é definida pela própria factory. Só para rodar no
  próprio computador com Podman: `DOCKER_HOST` e `TESTCONTAINERS_RYUK_DISABLED`.
- **Smoke:** `SMOKE_BASE_URL` (endereço do Ratio, obrigatória), `SMOKE_BROWSER` (canal do
  navegador, padrão `msedge`) e `CI` (definida pelo GitHub Actions). O endereço da homologação não
  fica no repositório.

## Como funciona

### O que dispara

- **Testes da API:** o `Backend CI` roda em PR para a `main` ou para a `us*`, em push na `main` e
  à mão (`workflow_dispatch`). Um push novo no PR cancela a execução anterior.
- **Smoke:** o `Acceptance` do Backend e o do Frontend rodam em push na `us*` e em PR para a `us*`
  que mexa nos caminhos do gatilho: no Backend, o workflow ou a pasta `acceptance/`; no Frontend, o
  workflow, o `web.config` ou os arquivos do smoke. Cada repositório faz checkout do outro na branch
  de mesmo nome ou, se ela não existe, na `main`.

### `Ratio.Api.Tests`, no job `Backend checks`

1. Restore travado, `dotnet format --verify-no-changes` e build Release, em `ubuntu-24.04`.
2. `dotnet test Ratio.slnx` com o filtro que exclui os dois projetos que precisam de banco.
3. Cada classe de teste recebe um `ApiFactory` (`IClassFixture<ApiFactory>`): a API sobe em memória
   com um mock no lugar de cada leitor e do `IDatabaseMigrator`. O teste programa o mock
   (`Setup(...).ReturnsAsync(...)`), faz a requisição HTTP e confere o status e o JSON.
4. Os resultados e a cobertura vão para o `backend-test-results-<sha>`.

### `Ratio.Api.IntegrationTests`, no job `Database checks`

1. Restore travado e build Release, em `ubuntu-24.04`; roda primeiro o `Ratio.Infrastructure.Tests`
   (frente BD) e depois o `Ratio.Api.IntegrationTests`.
2. **Uma vez por classe** (`IClassFixture<PostgresFixture>`): o Testcontainers sobe um contêiner
   `postgres:16` com ICU `pt-BR` e cria `pg_trgm` e `unaccent`.
3. **Antes de cada teste** (`IAsyncLifetime.InitializeAsync`):
   1. O `CreateDatabaseAsync()` cria um banco vazio `ratio_<guid>` no contêiner, com as extensões.
   2. `new RatioApiFactory(connectionString)` e `CreateClient()`: a API sobe em memória. Na subida,
      o serviço de migração roda o `DatabaseMigrator` real, que cria o schema `dw` e o journal
      `migrations.schema_versions`, como no servidor do cliente. O `CreateClient()` só devolve
      depois disso.
   3. O `LoadSampleAsync()` executa a carga de amostra no banco. O `HealthControllerTests` só
      carrega a amostra no teste de "Pronto", e o `CasesControllerTests` não usa a amostra.
   4. Se o teste precisa de dados que a amostra não tem, ele executa SQL próprio por cima. Exemplo:
      o `ThemePanelsControllerTests` insere recursos de 2º grau e câmaras e faz o `REFRESH` de
      `dw.case_current_result` e `dw.theme_by_judging_body`.
4. O teste chama o endpoint pelo `HttpClient` e confere o status e os campos do JSON com os valores
   exatos da carga.
5. No fim do teste, a API é descartada; no fim da classe, a fixture descarta o contêiner.
6. Os resultados e a cobertura vão para o `backend-database-test-results-<sha>`. O `Backend
   quality` usa os dois artefatos no Sonar.

```mermaid
flowchart TD
    PR[PR para us* ou main, push na main] --> CI[Backend CI]
    CI --> BC[Backend checks]
    CI --> DC[Database checks]
    BC --> AT[Ratio.Api.Tests<br/>API em memória com Moq, sem banco]
    DC --> IT[Ratio.Infrastructure.Tests<br/>frente BD]
    IT --> AIT[Ratio.Api.IntegrationTests]
    AIT --> C[contêiner postgres:16<br/>um por classe de teste]
    C --> DB[banco vazio por teste]
    DB --> API[API em memória<br/>aplica as migrations]
    API --> L[carga de amostra<br/>e SQL extra do teste]
    L --> H[GET pelo HttpClient<br/>confere status e JSON]
    AT --> Q[Backend quality / Sonar]
    H --> Q
```

### O que os testes da busca, do detalhe e dos painéis verificam

| Teste | Endpoint | Verifica |
| --- | --- | --- |
| `Reports_no_published_load_on_a_freshly_migrated_database` | `GET /health/ready` | banco recém-migrado, sem carga: 503 com `reason` "sem carga publicada" |
| `Reports_ready_after_the_sample_load` | `GET /health/ready` | depois da carga: 200 com `status` "Pronto" |
| `Finds_the_debt_collection_theme_by_search` | `GET /api/themes?q=cobranca%20de%20divida` | um tema só, `themeKey` 1, "Cobrança de dívida", `judgedCount` 40, `upheld` 34, `rejected` 6, `upheldRatio` 0.85, tribunais TJRJ e TJSP, período 2023 a 2025, `lastDecisionDate` 2025-09-02, `strengthScore` número e `level` texto |
| `Describes_the_loaded_cases_and_the_declared_scope_with_the_search` | mesmo endpoint | `provenance`: fonte `datajud`, "DataJud/CNJ", `extractedAt` 2026-10-01T12:00:00+00:00, `count` 76, `methodologyVersion` "1.0"; `scope`: "TJMG, TJRJ e TJSP", "cível" |
| `Lists_the_judged_themes_without_a_search_term` | `GET /api/themes` | `total` 3 e as chaves 1, 2 e 3 |
| `Returns_the_detail_of_the_theme_found_by_search` | `GET /api/themes/1` | nome, `caseCount` 40, `judgedCount` 40, `courtCount` 2, período, última decisão, a primeira frase do `summary.lead` e `count` 40 na proveniência |
| `Answers_not_found_for_an_unknown_theme_key` | `GET /api/themes/999999` | 404 com `detail` "Tema não encontrado." |
| `Compares_each_panel_with_the_appeals_of_its_court` | `GET /api/themes/1/panels` | `basis`; o TJSP com `n` 26 e `percentage` 0.5385; a 3ª Câmara com `n` 6, `percentage` 1 e `distanceInPoints` 46.2 |
| `Flags_only_the_panels_twenty_points_away_from_five_judged_appeals_up` | mesmo endpoint | a `rule` (20 pontos, mínimo de 5 julgados) e o `divergent` de cada câmara |
| `Leaves_a_single_judgment_and_the_bodies_that_are_not_panels_outside_the_panels` | mesmo endpoint | só as 4 câmaras com 2 ou mais julgamentos; a câmara com 1 julgamento, a "1ª Vara Cível" e o órgão sem nome ficam fora; `outsidePanels` 4 |
| `Answers_not_found_for_an_unknown_theme_key` | `GET /api/themes/999999/panels` | 404 com `detail` "Tema não encontrado." |

### O smoke no `Acceptance`

1. Os passos da frente de CI sobem, num runner `windows-2025`, o PostgreSQL, a API como serviço do
   Windows, a carga de amostra e o frontend no IIS, na porta 8080.
2. Rodam `Check the frontend and the API through IIS` (por HTTP, sem navegador) e `Check the API
   responses against the frontend contract`.
3. `Run the end-to-end smoke`: o Playwright abre o Edge que já está no runner, sem baixar
   navegador, e roda o `smoke.spec.ts` contra `http://127.0.0.1:8080`.
4. Em falha, `Upload the end-to-end smoke report` sobe o `smoke-report-<sha>`.
5. No Backend, o teste de carga k6 roda depois do smoke.

O que o smoke verifica, nesta ordem:

| Passo | Ação | Verifica |
| --- | --- | --- |
| Busca | abre `/`, digita `cobranca de divida` no campo "Tema do caso" e clica em "Buscar" | a URL `/busca?q=` |
| Lista | nenhuma | a lista "Temas" tem ao menos um link visível; guarda o título do primeiro |
| Detalhe | clica no primeiro tema | a URL `/tema/<número>` e um `h1` com exatamente o título guardado |
| Aba inicial | nenhuma | na lista "Abas do tema", a aba "Resumo" selecionada (`aria-selected="true"`) |
| Troca de aba | clica em "Base analítica" | a URL com `aba=base`, a aba selecionada e um painel visível |
| Volta | clica em "Resumo" | a URL com `aba=resumo`, a aba selecionada e um painel visível |

O passo `Check the frontend and the API through IIS` continua existindo: ele confere por HTTP a
tela inicial, a página do tema, a busca e o detalhe. O smoke confere o que ele não alcança: a lista
renderizada, o clique no tema e a troca de aba.

## Decisões

### PostgreSQL 16 descartável nos testes de integração da API (DVP-36)

- **Contexto:** os testes com Moq não pegam erro de SQL, de view ou de mapeamento.
- **Alternativas:** não registradas na issue nem no PR.
- **Por quê:** é o mesmo motor do cliente, com ICU `pt-BR`, `unaccent` e `pg_trgm`, que a busca
  usa. Um banco em memória não tem essas extensões nem essa collation, e um banco compartilhado
  faria um teste depender dos dados de outro.
- **Consequências:** precisa de Docker (ou Podman) na máquina e no runner. A imagem é `postgres:16`
  sem versão menor fixa, enquanto o `Acceptance` usa a 16.15.

### Dois projetos de teste da API, um com banco e outro com Moq

- **Contexto:** testar o comportamento da API rápido e sem Docker, e o SQL com dados reais.
- **Alternativas:** não registradas.
- **Por quê:** cada projeto roda num job. O `Backend checks` fica rápido e sem Docker, e o banco
  fica no `Database checks` (DVP-15).
- **Consequências:** um endpoint novo costuma ter teste nos dois. A regra: se o que se verifica
  depende do SQL, dos dados ou das migrations, vai no `Ratio.Api.IntegrationTests`; se depende só do
  que a API faz com o que o leitor devolve (status, validação, formato, erro, 503), vai no
  `Ratio.Api.Tests`.

### Nenhum leitor substituído no `Ratio.Api.IntegrationTests` (DVP-36)

- **Contexto:** um mock esconderia exatamente o que se quer testar.
- **Alternativas:** nenhuma.
- **Por quê:** o teste passa pela cadeia inteira: controller, aplicação, leitor Dapper e PostgreSQL.
- **Consequências:** um erro em qualquer camada derruba o teste. A mensagem de falha mostra o campo,
  não a camada.

### A API aplica as migrations na própria subida, também nos testes (DVP-36)

- **Contexto:** no servidor do cliente, as migrations rodam quando o serviço sobe.
- **Alternativas:** o teste rodar o `DatabaseMigrator` diretamente.
- **Por quê:** reproduz a subida do cliente e testa a inicialização junto.
- **Consequências:** cada teste paga a migração completa de um banco vazio.

### A carga de amostra do `Acceptance` também nos testes (DVP-36)

- **Contexto:** os testes precisam de dados conhecidos.
- **Alternativas:** não registradas.
- **Por quê:** um único conjunto de dados para os dois níveis, o teste de integração e o
  `Acceptance`.
- **Consequências:** as asserções usam os números dessa carga, e mudar a carga exige atualizar os
  testes ([Atualizar os testes quando a carga de amostra
  mudar](#atualizar-os-testes-quando-a-carga-de-amostra-mudar)). A carga não tem recursos de 2º
  grau nem órgãos julgadores, então os testes de painéis inserem dados próprios por cima.

### Conferir valores exatos, não só o formato (DVP-37 e DVP-38)

- **Contexto:** uma mudança de SQL pode manter o formato da resposta e mudar o número.
- **Alternativas:** nenhuma.
- **Por quê:** a issue pede que uma mudança de SQL ou de mapeamento que quebre um campo deixe o PR
  vermelho.
- **Consequências:** os testes quebram também com mudanças legítimas da carga ou da regra.

### Um banco novo por teste

- **Contexto:** isolamento entre os testes.
- **Alternativas:** nenhuma.
- **Por quê:** cada teste cria o seu `ratio_<guid>`, e nenhum vê os dados de outro.
- **Consequências:** custa tempo. O contêiner é reaproveitado dentro da classe.

### Os testes de painéis seguem a regra das câmaras (DVP-38)

- **Contexto:** a regra de câmara e de divergência da D-44.
- **Alternativas:** nenhuma.
- **Por quê:** só órgão colegiado conta como câmara, a câmara com 1 julgamento some, e a divergente
  fica a 20 pontos ou mais do tribunal, a partir de 5 julgados.
- **Consequências:** os testes de painéis quebram se a regra mudar.

### Playwright para o smoke (DVP-14)

- **Contexto:** o `Acceptance` só conferia por HTTP. Faltava um navegador para a lista, o clique e
  as abas.
- **Alternativas:** não houve comparação registrada.
- **Por quê:** roda o fluxo num navegador de verdade, usa o Edge já instalado e lê o endereço de
  uma variável de ambiente, como o `test:contract`.
- **Consequências:** uma dependência nova no `API5-Frontend`, que muda o `package-lock.json` junto.

### Edge como navegador padrão do smoke (DVP-14)

- **Contexto:** o `Acceptance` roda em Windows (`windows-2025`), e o servidor do cliente também.
- **Alternativas:** baixar o Chromium do Playwright (`npx playwright install`).
- **Por quê:** o Edge já está no runner e é pré-requisito do servidor: o instalador do
  [Deploy](../deploy/README.md) confere a versão dele. Nenhum dos dois precisa baixar navegador.
- **Consequências:** no Linux, sem Edge, é preciso instalar o Chromium e usar
  `SMOKE_BROWSER=chromium`.

### O endereço do smoke só por `SMOKE_BASE_URL` (DVP-14)

- **Contexto:** o mesmo smoke roda no runner e na homologação, e o endereço da homologação não pode
  ficar no repositório.
- **Alternativas:** nenhuma.
- **Por quê:** quem roda informa o endereço. Sem ele, o Playwright para com uma mensagem clara.
- **Consequências:** não há execução automática contra a homologação: alguém roda à mão.

### O smoke fica no `API5-Frontend`, fora de `src/` (DVP-14)

- **Contexto:** o teste é da tela, e os dois `Acceptance` já fazem checkout do frontend.
- **Alternativas:** nenhuma.
- **Por quê:** fica junto do código da tela. Fora de `src/`, não entra no Vitest, no Sonar nem na
  cobertura.
- **Consequências:** os dois `Acceptance` rodam o smoke, então um PR em qualquer um dos repositórios
  testa o fluxo inteiro.

### O smoke roda depois do teste de contrato e antes do k6 (DVP-14)

- **Contexto:** a ordem dos passos do `Acceptance`.
- **Alternativas:** nenhuma.
- **Por quê:** se a API ou o contrato já falharam, o smoke nem roda. E um fluxo quebrado falha
  antes do k6, que leva quase 2 minutos.
- **Consequências:** nenhuma.

### Termo de busca fixo, `cobranca de divida` (DVP-14)

- **Contexto:** o smoke precisa de um tema que exista.
- **Alternativas:** nenhuma.
- **Por quê:** é o mesmo termo das checagens por HTTP, do `test:contract` e do k6, e existe na
  carga de amostra.
- **Consequências:** se a carga deixar de ter esse tema, o smoke quebra junto com os outros.

### O smoke entrou sem commit `test:` vermelho antes (DVP-14)

- **Contexto:** a regra de TDD do time pede o teste vermelho antes da implementação.
- **Alternativas:** nenhuma.
- **Por quê:** o smoke cobre telas que já existiam e passa na primeira execução.
- **Consequências:** o commit do smoke é `test:`, sem `feat:` depois.

## Como fazer

### Rodar os testes da API no próprio computador

**Quando:** antes de abrir o PR, ou para reproduzir uma falha da CI.

**Antes de começar:** o SDK .NET `10.0.401` (do `global.json`); o Docker rodando, ou o Podman com a
API do Docker exposta (só para o `Ratio.Api.IntegrationTests`). Na primeira vez, o Testcontainers
baixa a imagem `postgres:16`.

1. Confira o SDK, na pasta `Ratio/`:
   ```
   dotnet --version
   ```
   Saída esperada: `10.0.401`. Se o SDK estiver em `~/.dotnet`:
   `export PATH="$HOME/.dotnet:$PATH" DOTNET_ROOT="$HOME/.dotnet"`.
2. Só com Podman sem root:
   ```
   systemctl --user start podman.socket
   export DOCKER_HOST=unix:///run/user/$UID/podman/podman.sock TESTCONTAINERS_RYUK_DISABLED=true
   ```
3. Os testes com Moq:
   ```
   dotnet test Ratio.Api.Tests/Ratio.Api.Tests.csproj -c Release
   ```
   Saída esperada: `Passed! - Failed: 0, Passed: 152`, em uns 8 segundos.
4. Os testes contra o banco:
   ```
   dotnet test Ratio.Api.IntegrationTests/Ratio.Api.IntegrationTests.csproj -c Release
   ```
   Saída esperada: `Passed! - Failed: 0, Passed: 30`, em menos de um minuto.
5. Só um conjunto de testes, com `--filter`. Exemplo, os da busca, do detalhe e dos painéis:
   ```
   dotnet test Ratio.Api.IntegrationTests/Ratio.Api.IntegrationTests.csproj -c Release --filter "FullyQualifiedName~HealthControllerTests|FullyQualifiedName~Controllers.ThemesControllerTests|FullyQualifiedName~ThemePanelsControllerTests"
   ```
   Saída esperada: `Passed: 11`.
6. O mesmo comando do job `Backend checks`:
   ```
   dotnet test Ratio.slnx --configuration Release --settings coverage.runsettings --filter "FullyQualifiedName!~Ratio.Infrastructure.Tests&FullyQualifiedName!~Ratio.Api.IntegrationTests"
   ```

**Como conferir:** código de saída 0. Com o Podman, `podman ps` mostra o `postgres:16` durante a
execução e não mostra depois.

**Como desfazer:** nada a desfazer. Para desligar o socket do Podman:
`systemctl --user stop podman.socket`.

### Escrever um teste novo de endpoint contra o banco

**Quando:** o comportamento depende do SQL, da view, das migrations ou dos dados.

**Antes de começar:** os testes rodando no próprio computador; uma branch de task criada a partir
da `us*`. O `ThemesControllerTests` é o modelo.

1. Crie `Ratio/Ratio.Api.IntegrationTests/Controllers/<Nome>ControllerTests.cs`:
   ```csharp
   using System.Net;
   using System.Net.Http.Json;
   using System.Text.Json;

   namespace Ratio.Api.IntegrationTests.Controllers;

   public class ThemeXControllerTests(PostgresFixture postgres) : IClassFixture<PostgresFixture>, IAsyncLifetime
   {
       private RatioApiFactory _api = null!;
       private HttpClient _client = null!;

       public async Task InitializeAsync()
       {
           _api = new RatioApiFactory(await postgres.CreateDatabaseAsync());
           _client = _api.CreateClient();
           await _api.LoadSampleAsync();
       }

       public Task DisposeAsync() => _api.DisposeAsync().AsTask();

       [Fact]
       public async Task Describes_the_behavior_in_one_sentence()
       {
           var response = await _client.GetAsync("/api/themes/1/x");
           var body = await response.Content.ReadFromJsonAsync<JsonElement>();

           Assert.Equal(HttpStatusCode.OK, response.StatusCode);
       }
   }
   ```
2. Mantenha a ordem: `CreateClient()` antes de `LoadSampleAsync()`, porque é a subida da API que
   cria o schema.
3. Se a amostra não tiver os dados que o teste precisa, execute SQL próprio depois do
   `LoadSampleAsync()` com `NpgsqlDataSource.Create(...)` e termine com o `REFRESH MATERIALIZED
   VIEW` das views afetadas. O modelo é o `ThemePanelsControllerTests`.
4. Dê ao teste um nome em inglês que descreva o comportamento numa frase. Confira os valores exatos
   da carga, não só o formato, e não escreva comentários no código.
5. Rode e veja o teste falhar pelo motivo certo. Faça o commit `test: ...` (só a linha de assunto,
   em inglês). Implemente e faça o commit `feat: ...`.
6. Abra o PR da task para a `us*`.

**Como conferir:** no PR, o check `Database checks` verde e, no log do passo `Run API integration
tests with disposable PostgreSQL`, o total de testes maior.

**Como desfazer:** `git revert <sha>` dos commits.

### Escrever um teste novo com Moq

**Quando:** o comportamento é o que a API faz com o que o leitor devolve: status, validação,
formato do JSON, 404, 503 ou observabilidade.

**Antes de começar:** uma branch de task criada a partir da `us*`. O modelo é o
`Ratio.Api.Tests/Controllers/ThemePanelsControllerTests.cs`.

1. Crie a classe em `Ratio/Ratio.Api.Tests/Controllers/` com `IClassFixture<ApiFactory>` e
   `private readonly HttpClient _client = factory.CreateClient();`.
2. Se o leitor for novo, acrescente ao `ApiFactory` a propriedade
   `public Mock<INovoReader> NovoReader { get; } = new();` e o
   `services.AddSingleton(NovoReader.Object);` no `ConfigureTestServices`.
3. No teste, programe o mock com
   `factory.<Reader>.Setup(reader => reader.Metodo(..., It.IsAny<CancellationToken>())).ReturnsAsync(...)`,
   chame o endpoint e confira a resposta.
4. Como o `ApiFactory` é compartilhado pela classe, use chaves diferentes em cada teste (por
   exemplo, 412 e 999) para um `Setup` não interferir no outro.
5. Commit `test:` vermelho e depois `feat:`.

**Como conferir:** o check `Backend checks` verde e o total do `Ratio.Api.Tests` maior.

**Como desfazer:** `git revert <sha>`.

### Atualizar os testes quando a carga de amostra mudar

**Quando:** alguém alterou a `acceptance/sample-load.sql`, por exemplo por causa de uma migration
nova, de um tema novo ou de uma view nova.

**Antes de começar:** os testes rodando no próprio computador.

1. Rode o `Ratio.Api.IntegrationTests` inteiro.
2. Para cada asserção que falhar, procure na carga o valor novo (contagens, `count` da proveniência,
   período, chaves dos temas) e atualize o teste.
3. Se a carga ganhou uma materialized view nova, ela precisa do `REFRESH` no fim do arquivo. Sem
   ele, o endpoint lê a view vazia.
4. A mesma carga roda no `Acceptance`. Avise a frente de CI (`victorgsnogueira`) se mudou algo que
   o passo `Check the frontend and the API through IIS` confere.

**Como conferir:** `Passed: 30` (ou o novo total) no próprio computador e o `Database checks` verde.

**Como desfazer:** `git revert <sha>`.

### Rodar o smoke contra a homologação ou local

**Quando:** depois de instalar uma versão na homologação, ou para reproduzir uma falha do smoke no
`Acceptance`.

**Antes de começar:** uma máquina que alcance o servidor, com o `API5-Frontend` clonado; Node
`24.15.0` ou mais novo, abaixo do 25 (`ratio/.node-version`), e npm `11.12.1`; o Edge instalado,
ou o Chromium do Playwright (passo 3); o endereço do Ratio. O da homologação fica com a frente de
Deploy e não vai para o repositório.

1. Instale as dependências:
   ```
   cd API5-Frontend/ratio
   npm ci
   ```
2. Entre na pasta da tela: `cd apps/web`.
3. Só sem Edge (Linux): baixe o Chromium, cerca de 126 MiB em `~/.cache/ms-playwright`, e use
   `SMOKE_BROWSER=chromium` no passo 4:
   ```
   npx playwright install chromium
   ```
4. Rode o smoke:
   ```
   SMOKE_BASE_URL=<endereço do Ratio> npm run test:smoke
   ```
   No PowerShell:
   ```
   $env:SMOKE_BASE_URL = '<endereço do Ratio>'; npm run test:smoke
   ```
   Saída esperada: `✓ 1 e2e/smoke.spec.ts:5:1 › goes from the search to the detail of a theme and
   switches its tabs` e `1 passed`.

Para rodar contra a tela local: a API em `http://127.0.0.1:5000` com a carga, o `npm run dev` com o
`VITE_API_URL` apontando para ela (modelo em `.env.example`), e `SMOKE_BASE_URL=http://localhost:5173`.

**Como conferir:** código de saída 0. Em falha, `npx playwright show-report` abre o relatório, e o
trace e o screenshot ficam em `test-results/e2e/`.

**Como desfazer:** nada a desfazer: o smoke só lê. Para apagar os relatórios, remova as pastas
`playwright-report/` e `test-results/e2e/`.

### Entender uma falha de teste na CI

**Quando:** um check de teste ficou vermelho no PR.

**Antes de começar:** leitura no repositório e, para os comandos, o `gh` autenticado.

1. No PR, veja qual check falhou: `Backend checks` (Moq) ou `Database checks` (banco).
2. Abra o log do passo `Run application tests` ou `Run API integration tests with disposable
   PostgreSQL`. O xUnit mostra `[FAIL]`, o nome do teste e a asserção (`Expected` e `Actual`).
3. Se a falha está no `Database checks`, mas no passo do `Ratio.Infrastructure.Tests`, ela é da
   frente BD: o passo da API nem chega a rodar.
4. Para ver só o que falhou e baixar os artefatos (`.trx` e cobertura):
   ```
   gh run view <id> -R Concord-API/API5-Backend --log-failed
   gh run download <id> -R Concord-API/API5-Backend
   ```
5. Reproduza no próprio computador com o `--filter` do teste.
6. Se a falha é no `Acceptance`, passo `Run the end-to-end smoke`, o log mostra o passo do
   `smoke.spec.ts` que falhou. Baixe o `smoke-report-<sha>`, abra com
   `npx playwright show-report <pasta>/playwright-report` e veja o trace em `test-results/e2e/`.
   Reproduza com o smoke local, no mesmo commit.

**Como conferir:** o teste passa no próprio computador e o check fica verde depois do push.

**Como desfazer:** não se aplica: só leitura.

## Como saber se está funcionando

- Os checks `Backend checks` e `Database checks` verdes nos PRs e no push da `main` do
  `API5-Backend`.
- No log da CI, na execução da `us0` de 03/12/2026:
  - `Ratio.Api.Tests`: `Passed: 152`, em 4 segundos;
  - `Ratio.Api.IntegrationTests`: `Passed: 30`, em 14 segundos.
- Os 30 casos do `Ratio.Api.IntegrationTests`, por classe: `HealthControllerTests` 2,
  `ThemesControllerTests` 5, `ThemePanelsControllerTests` 4, `CasesControllerTests` 3,
  `ThemeCitationTests` 6, `ThemeExportControllerTests` 4, `DatabaseTracesTests` 5 e
  `WarehouseMetricsStartupTests` 1.
- O job `Database checks` inteiro, com os testes da frente BD, levou entre 1min40 e 3min20 nas
  execuções de 29/11 e 03/12/2026.
- Os artefatos `backend-test-results-<sha>` e `backend-database-test-results-<sha>` em cada
  execução, com `.trx` e cobertura.
- A cobertura dos projetos no SonarQube Cloud (projeto `Concord-API_API5-Backend`).
- Smoke no `Acceptance`: o passo `Run the end-to-end smoke` verde e o `Upload the end-to-end smoke
  report` pulado. Nos PRs da DVP-14, em 03/12/2026, o passo levou uns 8 segundos nos dois
  repositórios.

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| `A compatible .NET SDK was not found. Requested SDK version: 10.0.401` | o terminal usa outro SDK, como o do sistema | instalar o 10.0.401 ou pô-lo no `PATH` ([Rodar os testes da API](#rodar-os-testes-da-api-no-próprio-computador), passo 1) |
| Testcontainers: "Docker is either not running or misconfigured" | sem Docker, ou Podman sem o socket da API do Docker, ou `DOCKER_HOST` não definido no terminal | ligar o Docker; com Podman, o passo 2 de [Rodar os testes da API](#rodar-os-testes-da-api-no-próprio-computador) |
| Socket do Podman num caminho longo: `bind: invalid argument` | o caminho passa do limite de socket Unix do sistema | usar o socket padrão, `/run/user/$UID/podman/podman.sock` |
| O contêiner auxiliar Ryuk do Testcontainers não funciona com Podman sem root | causa não identificada | `TESTCONTAINERS_RYUK_DISABLED=true`. Os testes já descartam os contêineres que criam |
| A primeira execução demora muito mais | download da imagem `postgres:16` e compilação | baixar a imagem antes: `docker pull postgres:16` ou `podman pull docker.io/library/postgres:16` |
| Teste de integração falha depois de uma mudança na carga de amostra | as asserções usam os números da carga | [Atualizar os testes quando a carga de amostra mudar](#atualizar-os-testes-quando-a-carga-de-amostra-mudar) |
| O endpoint devolve lista vazia só no teste | materialized view não atualizada depois do SQL do teste | `REFRESH MATERIALIZED VIEW` no fim do SQL extra |
| O smoke para no início com `Set SMOKE_BASE_URL to the address of the running Ratio.` | `SMOKE_BASE_URL` não definida | definir a variável |
| No Linux, o Playwright não acha o `msedge` | o padrão é o Edge, que não está instalado | `npx playwright install chromium` e `SMOKE_BROWSER=chromium` |
| O smoke falha em `toHaveURL(/\/busca\?q=/)` ou não acha a lista "Temas" | a API não responde ou não tem carga, e a busca não devolve tema | conferir no mesmo endereço se o `/health/ready` responde `status` "Pronto" |
| O smoke não acha um campo, botão ou aba pelo nome | um texto da tela mudou ("Tema do caso", "Buscar", "Temas", "Abas do tema", "Resumo", "Base analítica") | atualizar o `smoke.spec.ts` no mesmo PR que muda a tela |
| O `npm test` passa a rodar o `e2e/smoke.spec.ts` e falha | alguém tirou `e2e/**` do `exclude` do Vitest no `vite.config.ts` | devolver a exclusão: o smoke é do Playwright, não do Vitest |

## Para continuar

**Pela metade:**

- **Smoke (DVP-14):** está na `us0` dos dois repositórios ([Backend
  #214](https://github.com/Concord-API/API5-Backend/pull/214) e [Frontend
  #140](https://github.com/Concord-API/API5-Frontend/pull/140)). Falta:
  - o merge na `main` ([Backend #216](https://github.com/Concord-API/API5-Backend/pull/216) e
    [Frontend #141](https://github.com/Concord-API/API5-Frontend/pull/141));
  - a primeira execução contra a homologação. Falta o acesso de rede e o endereço do servidor, e
    não se sabe se a carga de lá tem o tema `cobranca de divida`.

**Endpoints sem teste no `Ratio.Api.IntegrationTests`** (têm teste só com Moq):

- `GET /api/themes/{key}/precedents`;
- `GET /api/themes/{key}/rulings`;
- `GET /api/themes/{key}/cases`: o `ThemeExportControllerTests` usa para comparar com a exportação,
  mas não tem teste próprio contra o banco;
- `GET /health`: só usado como espera, sem asserção.

**Limitações aceitas:**

- Os testes da API rodam em Linux, com o PostgreSQL em contêiner. Windows, IIS e o serviço do
  Windows ficam com o `Acceptance`.
- A imagem é `postgres:16` sem versão menor fixa; o `Acceptance` usa a 16.15.
- A `PostgresFixture` está duplicada no `Ratio.Api.IntegrationTests` e no
  `Ratio.Infrastructure.Tests`.
- A carga de amostra é pequena e escrita à mão. Não é a carga gerada pelo Pipeline.
- O smoke faz um caminho só: o primeiro tema da busca `cobranca de divida`. Não cobre filtros, a
  página de processo nem a exportação, e não confere o conteúdo das abas, só que a aba fica
  selecionada e que o painel aparece.
- Contra a homologação, o smoke só roda à mão.

**Melhorias sugeridas:**

- Rodar o smoke contra a homologação sem depender de alguém, com um script como o
  `Invoke-LoadTest.ps1` do k6 ou com um workflow, e o endereço fora do repositório.
- Testes de integração para `precedents`, `rulings` e `cases`.
- Fixar a imagem em `postgres:16.15`, igual ao `Acceptance`.
- Uma única `PostgresFixture` para os dois projetos.

**Acessos para quem assumir:**

- Escrita no `API5-Backend` e no `API5-Frontend` (PRs para a `us*`).
- Membro do time `code-reviewers`, para aprovar PRs para a `main`.
- Leitura do SonarQube Cloud, organização `concord-api`, para ver a cobertura.
- Para o smoke contra a homologação: acesso de rede ao servidor e o endereço dele, com a frente de
  Deploy.

## Referências

**Tasks e PRs:**

| Task | PRs |
| --- | --- |
| [DVP-36](https://github.com/Concord-API/API-5/issues/289) Run the API against a disposable PostgreSQL in the integration tests | [Backend #109](https://github.com/Concord-API/API5-Backend/pull/109) |
| [DVP-37](https://github.com/Concord-API/API-5/issues/290) Test the theme search and detail endpoints against the sample load | [Backend #110](https://github.com/Concord-API/API5-Backend/pull/110) |
| [DVP-38](https://github.com/Concord-API/API-5/issues/291) Test the theme panels endpoint against the sample load | [Backend #117](https://github.com/Concord-API/API5-Backend/pull/117) |
| [DVP-14](https://github.com/Concord-API/API-5/issues/183) Add the end-to-end smoke test from search to theme detail | [Backend #214](https://github.com/Concord-API/API5-Backend/pull/214) e [Frontend #140](https://github.com/Concord-API/API5-Frontend/pull/140) para a `us0`; [Backend #216](https://github.com/Concord-API/API5-Backend/pull/216) e [Frontend #141](https://github.com/Concord-API/API5-Frontend/pull/141) para a `main` |
| [DVP-39](https://github.com/Concord-API/API-5/issues/292) Document where the API integration tests live and which CI job runs them | fechada como não planejada; substituída por esta doc ([DVP-83](https://github.com/Concord-API/API-5/issues/413)) |

**Tasks relacionadas de outras frentes:** DVP-15, job de banco
([Backend #83](https://github.com/Concord-API/API5-Backend/pull/83), `JoaoBaranov`); DVP-03,
`Acceptance` ([Backend #73](https://github.com/Concord-API/API5-Backend/pull/73),
`victorgsnogueira`); DVP-13, homologação ([issue #182](https://github.com/Concord-API/API-5/issues/182),
`victorgsnogueira` e `IsaacOliveiraSouza`). A `acceptance/sample-load.sql` foi criada por
`victorgsnogueira` em 20/10/2026 e ajustada por ele e por `JoaoBaranov` em 22/10/2026.

**Docs das outras frentes:** [CI](../ci/README.md), [Deploy](../deploy/README.md),
[Monitoramento](../monitoring/README.md) e [BD](../database/README.md).

**Documentação oficial:**

- [.NET](https://learn.microsoft.com/dotnet/core/tools/dotnet-test) SDK 10.0.401: `dotnet test`.
- [Testes de integração no ASP.NET Core](https://learn.microsoft.com/aspnet/core/test/integration-tests):
  `WebApplicationFactory`, `Microsoft.AspNetCore.Mvc.Testing` 10.0.0.
- [xUnit](https://xunit.net/docs/shared-context) 2.9.3: `IClassFixture` e `IAsyncLifetime`.
- [Moq](https://github.com/devlooped/moq) 4.20.72.
- [Testcontainers for .NET](https://dotnet.testcontainers.org/modules/postgres/) 4.7.0, módulo
  PostgreSQL.
- [coverlet](https://github.com/coverlet-coverage/coverlet) 6.0.4.
- [PostgreSQL 16](https://www.postgresql.org/docs/16/).
- [Podman](https://docs.podman.io/en/latest/markdown/podman-system-service.1.html) com a API
  compatível com o Docker.
- [Playwright Test](https://playwright.dev/docs/intro) 1.65.1 e
  [canais de navegador](https://playwright.dev/docs/browsers) (`msedge`, `chromium`).
