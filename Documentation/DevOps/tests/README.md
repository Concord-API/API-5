# Tests

The Tests front makes sure the Ratio API answers correctly over HTTP, with real data: every task
PR runs the API against a disposable PostgreSQL with the sample load and checks the exact numbers
of the search, the detail and the panels. The end-to-end smoke opens the screen in a browser and
walks the user's path, from the search to the theme detail.

See the portuguese(br) version [here](../../pt_br/DevOps/tests/README.md).

| | |
| --- | --- |
| Built by | `vp-p` |
| Repositories | [API5-Backend](https://github.com/Concord-API/API5-Backend): API tests in [`Ratio/Ratio.Api.IntegrationTests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests) and [`Ratio/Ratio.Api.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.Tests); [API5-Frontend](https://github.com/Concord-API/API5-Frontend): smoke in [`ratio/apps/web/e2e/`](https://github.com/Concord-API/API5-Frontend/tree/us0/ratio/apps/web/e2e) |
| Tasks | [DVP-36](https://github.com/Concord-API/API-5/issues/289), [DVP-37](https://github.com/Concord-API/API-5/issues/290), [DVP-38](https://github.com/Concord-API/API-5/issues/291), [DVP-14](https://github.com/Concord-API/API-5/issues/183), [DVP-39](https://github.com/Concord-API/API-5/issues/292) |
| Updated on | Dec 4, 2026 |

## Overview

The front has three parts:

1. **`Ratio.Api.IntegrationTests`:** the API starts in memory against a disposable PostgreSQL 16,
   applies its own migrations and reads the sample load `acceptance/sample-load.sql`. No part is
   replaced: the test goes through the controller, the application, the Dapper reader and the
   database. It catches SQL, view and mapping errors.
2. **`Ratio.Api.Tests`:** the API starts in memory with the database readers replaced by Moq. It
   tests what the API does with what the reader returns: status, JSON body, validation, errors and
   observability. It needs no database and no Docker.
3. **End-to-end smoke (DVP-14):** a Playwright test that opens Ratio in the browser and goes search
   → list → detail → tab switch, against the API and the frontend served by IIS.

Where each part comes in on the code's path:

- **Task PR to `us*`:** the `Backend CI` runs `Ratio.Api.Tests` in the `Backend checks` job and
  `Ratio.Api.IntegrationTests` in the `Database checks` job. Both jobs are required by the `us*`
  ruleset: a red test blocks the merge.
- **`us*` → `main` PR and push to `main`:** the same jobs run again, and their coverage feeds
  `Backend quality` (Sonar).
- **Push to `us*`:** the Backend and the Frontend `Acceptance` run the smoke, after the HTTP checks
  and the contract test.
- **Homologation:** the same smoke runs by hand, from a machine that reaches the server
  ([Run the smoke](#run-the-smoke-against-homologation-or-locally)).

Who the front talks to:

- **[CI](../ci/README.md) (`victorgsnogueira`):** owns `ci.yml`, `acceptance.yml`, k6 and
  `acceptance/sample-load.sql`. This front added the `Run API integration tests with disposable
  PostgreSQL` step to the `Database checks` job and, in DVP-14, the smoke steps to the
  `acceptance.yml` of both repositories.
- **Database (`JoaoBaranov`):** owns the `Database checks` job (DVP-15) and
  `Ratio.Infrastructure.Tests` (migrations, upgrade and drift). This front's tests depend on the
  migrations and on the `dw` schema.
- **Frontend:** the smoke finds the elements by the screen's texts and accessibility roles (the
  "Tema do caso" field, the "Buscar" button, the "Temas" list, the "Resumo" and "Base analítica"
  tabs). Changing those texts breaks the smoke.
- **[Deploy](../deploy/README.md) (`IsaacOliveiraSouza`):** the smoke against homologation needs the
  server up, with the load, and its address.
- **[Monitoring](../monitoring/README.md) (`thiagosabreu`):** added observability tests to
  `Ratio.Api.IntegrationTests` (`DatabaseTracesTests`, `WarehouseMetricsStartupTests`).
- **Other authors of tests in `Ratio.Api.IntegrationTests`:** `RichardCordeiro`
  (`ThemeCitationTests`), `IsaacOliveiraSouza` (`ThemeExportControllerTests`) and
  `victorgsnogueira` (`CasesControllerTests`).

What breaks if the front stops:

- A SQL, view or mapping change that breaks a field of the search, the detail or the panels is no
  longer caught in the task PR. It would only show up in `Acceptance`, which checks less, or in
  homologation.
- Starting the API against a real database (migrations on startup and reading the load) is no
  longer checked on every PR.
- The tests other fronts already put in `Ratio.Api.IntegrationTests` keep running, but with no
  owner for the fixture, the factory and the rule for where each test goes.
- The smoke stays in `Acceptance`, but with no owner to fix the test when the screen changes.

## What exists

### API tests

| Item | Where it lives | What it is for |
| --- | --- | --- |
| `Ratio.Api.IntegrationTests` | [`API5-Backend/Ratio/Ratio.Api.IntegrationTests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests) | HTTP tests of the API against a disposable PostgreSQL 16 with the sample load: 25 methods, 30 cases |
| `Ratio.Api.IntegrationTests.csproj` | same folder | references `Ratio.Api`, `Microsoft.AspNetCore.Mvc.Testing`, `Testcontainers.PostgreSql` and `OpenTelemetry.Exporter.InMemory`. Copies `acceptance/sample-load.sql` to the test output folder |
| `PostgresFixture` | [`PostgresFixture.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.IntegrationTests/PostgresFixture.cs) | starts the `postgres:16` container with the ICU `pt-BR` collation and creates the `pg_trgm` and `unaccent` extensions. `CreateDatabaseAsync()` creates a `ratio_<guid>` database with the extensions and returns the connection string |
| `RatioApiFactory` | [`RatioApiFactory.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.IntegrationTests/RatioApiFactory.cs) | `WebApplicationFactory<Program>` with `ConnectionStrings:Ratio` pointing to the created database. `LoadSampleAsync()` runs the sample load on that database |
| `HealthControllerTests` | [`Controllers/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests/Controllers) | `/health/ready` before and after the load (DVP-36) |
| `ThemesControllerTests` | same folder | theme search, list and detail (DVP-37) |
| `ThemePanelsControllerTests` | same folder | panels (chambers) of a theme (DVP-38) |
| `CasesControllerTests` | same folder | `/api/cases/{number}` with public fields only and no sealed case (`victorgsnogueira`). Does not use the sample load: it inserts its own data |
| `ThemeCitationTests` | same folder | theme citation in the detail (`RichardCordeiro`) |
| `ThemeExportControllerTests` | same folder | CSV export equal to the list on the screen (`IsaacOliveiraSouza`) |
| `DatabaseTracesTests` | [`Observability/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.IntegrationTests/Observability) | Npgsql spans inside the request span, with no password and no search text (`thiagosabreu`) |
| `WarehouseMetricsStartupTests` | same folder | DW metrics read only after the migration (`thiagosabreu`) |
| `Ratio.Api.Tests` | [`API5-Backend/Ratio/Ratio.Api.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api.Tests) | HTTP tests of the API with the readers replaced by Moq: 152 cases |
| `ApiFactory` | [`ApiFactory.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.Tests/ApiFactory.cs) | `WebApplicationFactory<Program>` with a `Mock<...>` for each reader (`IThemeSearchReader`, `IThemeDetailReader`, `IPanelAlignmentReader` and the others) and for `IDatabaseMigrator`, with a dummy `ConnectionStrings:Ratio` |
| Sample load | [`API5-Backend/acceptance/sample-load.sql`](https://github.com/Concord-API/API5-Backend/blob/main/acceptance/sample-load.sql) | 108 lines of handwritten SQL: 3 themes (`Cobrança de dívida`, `Negativação após quitação`, `Juros abusivos em contrato bancário`) in TJSP, TJRJ and TJMG, and the `REFRESH` of 10 materialized views, in one transaction. The same one `Acceptance` uses. It assumes a freshly migrated database: it has no `TRUNCATE` |

### Configuration and CI

| Item | Where it lives | What it is for |
| --- | --- | --- |
| `Directory.Build.props` | [`API5-Backend/Ratio/Directory.Build.props`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Directory.Build.props) | in every project with `IsTestProject`: `coverlet.collector`, `Microsoft.NET.Test.Sdk`, `Moq`, `xunit`, `xunit.runner.visualstudio` and `using Xunit` |
| `Directory.Packages.props` | [`API5-Backend/Ratio/Directory.Packages.props`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Directory.Packages.props) | central versions: `xunit` 2.9.3, `Moq` 4.20.72, `Testcontainers.PostgreSql` 4.7.0, `Microsoft.AspNetCore.Mvc.Testing` 10.0.0, `coverlet.collector` 6.0.4 and `Microsoft.NET.Test.Sdk` 17.12.0 |
| `packages.lock.json` | in each test project | locked dependencies: CI restores with `--locked-mode` |
| `coverage.runsettings` | [`API5-Backend/Ratio/coverage.runsettings`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/coverage.runsettings) | `XPlat code coverage` in the `cobertura` and `opencover` formats |
| `global.json` | [`API5-Backend/global.json`](https://github.com/Concord-API/API5-Backend/blob/main/global.json) | .NET SDK `10.0.401` |
| `Backend checks` job, `Run application tests` step | [`API5-Backend/.github/workflows/ci.yml`](https://github.com/Concord-API/API5-Backend/blob/main/.github/workflows/ci.yml) | `dotnet test Ratio.slnx` with a filter that excludes `Ratio.Infrastructure.Tests` and `Ratio.Api.IntegrationTests`: runs `Ratio.Application.Tests` and `Ratio.Api.Tests` |
| `Database checks` job, `Run API integration tests with disposable PostgreSQL` step | same file | `dotnet test` of `Ratio.Api.IntegrationTests`, after the `Ratio.Infrastructure.Tests` step |
| `backend-test-results-<sha>` artifact | `Backend CI`, `Backend checks` job | `.trx` and coverage of `Ratio.Application.Tests` and `Ratio.Api.Tests`, kept for 14 days |
| `backend-database-test-results-<sha>` artifact | `Backend CI`, `Database checks` job | `.trx` and coverage of `Ratio.Infrastructure.Tests` and `Ratio.Api.IntegrationTests`, kept for 14 days |

### End-to-end smoke

The smoke files are in `us0` of both repositories and go to `main` with the PRs
[Backend #216](https://github.com/Concord-API/API5-Backend/pull/216) and
[Frontend #141](https://github.com/Concord-API/API5-Frontend/pull/141).

| Item | Where it lives | What it is for |
| --- | --- | --- |
| `smoke.spec.ts` | [`API5-Frontend/ratio/apps/web/e2e/smoke.spec.ts`](https://github.com/Concord-API/API5-Frontend/blob/us0/ratio/apps/web/e2e/smoke.spec.ts) | one Playwright test, `goes from the search to the detail of a theme and switches its tabs`: search → list → detail → tab switch |
| `playwright.config.ts` | [`API5-Frontend/ratio/apps/web/playwright.config.ts`](https://github.com/Concord-API/API5-Frontend/blob/us0/ratio/apps/web/playwright.config.ts) | address in `SMOKE_BASE_URL`; browser in `SMOKE_BROWSER`, with Edge (`msedge`) as the default; `locale` `pt-BR`; 60 s per test and 15 s per `expect`; one retry when `CI` is set; report in `playwright-report/`; trace and screenshot only on failure, in `test-results/e2e/` |
| `test:smoke` script | `API5-Frontend/ratio/apps/web/package.json` | runs `playwright test` |
| `@playwright/test` 1.65.1 | `API5-Frontend/ratio/apps/web/package.json` | runs the smoke, pinned to an exact version |
| Exclusions | `vite.config.ts`, `eslint.config.js`, `tsconfig.node.json` and `.gitignore` of `API5-Frontend` | Vitest does not run `e2e/**`; ESLint and Git ignore the reports; `tsconfig.node.json` type-checks `e2e`. Outside `src/`, the smoke is not in Sonar or in the coverage |
| `Run the end-to-end smoke` step | `.github/workflows/acceptance.yml` of the Backend and the Frontend | `npm run test:smoke` with `SMOKE_BASE_URL=http://127.0.0.1:8080`, the runner's IIS |
| `Upload the end-to-end smoke report` step | same file | on failure only: the `smoke-report-<sha>` artifact with the report and the trace, kept for 14 days |
| `Acceptance` trigger in the Frontend | `API5-Frontend/.github/workflows/acceptance.yml` | a PR to `us*` that touches `ratio/apps/web/e2e/**` or `playwright.config.ts` also runs `Acceptance` |

### Secrets and variables

- **Secrets:** none. `SONAR_TOKEN` belongs to the `Backend quality` job, of the CI front.
- **API tests:** `ConnectionStrings:Ratio` is set by the factory itself. Only to run on your own
  computer with Podman: `DOCKER_HOST` and `TESTCONTAINERS_RYUK_DISABLED`.
- **Smoke:** `SMOKE_BASE_URL` (Ratio's address, required), `SMOKE_BROWSER` (browser channel,
  `msedge` by default) and `CI` (set by GitHub Actions). The homologation address is not in the
  repository.

## How it works

### What triggers it

- **API tests:** the `Backend CI` runs on PRs to `main` or `us*`, on pushes to `main` and by hand
  (`workflow_dispatch`). A new push to the PR cancels the previous run.
- **Smoke:** the Backend and the Frontend `Acceptance` run on pushes to `us*` and on PRs to `us*`
  that touch the trigger paths: in the Backend, the workflow or the `acceptance/` folder; in the
  Frontend, the workflow, `web.config` or the smoke files. Each repository checks out the other on
  the branch with the same name or, if it does not exist, on `main`.

### `Ratio.Api.Tests`, in the `Backend checks` job

1. Locked restore, `dotnet format --verify-no-changes` and Release build, on `ubuntu-24.04`.
2. `dotnet test Ratio.slnx` with the filter that excludes the two projects that need a database.
3. Each test class gets an `ApiFactory` (`IClassFixture<ApiFactory>`): the API starts in memory
   with a mock in place of each reader and of `IDatabaseMigrator`. The test sets up the mock
   (`Setup(...).ReturnsAsync(...)`), makes the HTTP request and checks the status and the JSON.
4. The results and the coverage go to `backend-test-results-<sha>`.

### `Ratio.Api.IntegrationTests`, in the `Database checks` job

1. Locked restore and Release build, on `ubuntu-24.04`; `Ratio.Infrastructure.Tests` (Database
   front) runs first, then `Ratio.Api.IntegrationTests`.
2. **Once per class** (`IClassFixture<PostgresFixture>`): Testcontainers starts a `postgres:16`
   container with ICU `pt-BR` and creates `pg_trgm` and `unaccent`.
3. **Before each test** (`IAsyncLifetime.InitializeAsync`):
   1. `CreateDatabaseAsync()` creates an empty `ratio_<guid>` database in the container, with the
      extensions.
   2. `new RatioApiFactory(connectionString)` and `CreateClient()`: the API starts in memory. On
      startup, the migration service runs the real `DatabaseMigrator`, which creates the `dw`
      schema and the `migrations.schema_versions` journal, as on the client's server.
      `CreateClient()` only returns after that.
   3. `LoadSampleAsync()` runs the sample load on the database. `HealthControllerTests` only loads
      the sample in the "Pronto" test, and `CasesControllerTests` does not use the sample.
   4. If the test needs data the sample does not have, it runs its own SQL on top. Example:
      `ThemePanelsControllerTests` inserts second-instance appeals and chambers and runs the
      `REFRESH` of `dw.case_current_result` and `dw.theme_by_judging_body`.
4. The test calls the endpoint through the `HttpClient` and checks the status and the JSON fields
   against the exact values of the load.
5. At the end of the test, the API is disposed; at the end of the class, the fixture disposes of
   the container.
6. The results and the coverage go to `backend-database-test-results-<sha>`. `Backend quality`
   uses both artifacts in Sonar.

```mermaid
flowchart TD
    PR[PR to us* or main, push to main] --> CI[Backend CI]
    CI --> BC[Backend checks]
    CI --> DC[Database checks]
    BC --> AT[Ratio.Api.Tests<br/>API in memory with Moq, no database]
    DC --> IT[Ratio.Infrastructure.Tests<br/>Database front]
    IT --> AIT[Ratio.Api.IntegrationTests]
    AIT --> C[postgres:16 container<br/>one per test class]
    C --> DB[empty database per test]
    DB --> API[API in memory<br/>applies the migrations]
    API --> L[sample load<br/>and the test's extra SQL]
    L --> H[GET through HttpClient<br/>checks status and JSON]
    AT --> Q[Backend quality / Sonar]
    H --> Q
```

### What the search, detail and panel tests check

| Test | Endpoint | Checks |
| --- | --- | --- |
| `Reports_no_published_load_on_a_freshly_migrated_database` | `GET /health/ready` | freshly migrated database, no load: 503 with `reason` "sem carga publicada" |
| `Reports_ready_after_the_sample_load` | `GET /health/ready` | after the load: 200 with `status` "Pronto" |
| `Finds_the_debt_collection_theme_by_search` | `GET /api/themes?q=cobranca%20de%20divida` | a single theme, `themeKey` 1, "Cobrança de dívida", `judgedCount` 40, `upheld` 34, `rejected` 6, `upheldRatio` 0.85, courts TJRJ and TJSP, period 2023 to 2025, `lastDecisionDate` 2025-09-02, `strengthScore` a number and `level` a string |
| `Describes_the_loaded_cases_and_the_declared_scope_with_the_search` | same endpoint | `provenance`: source `datajud`, "DataJud/CNJ", `extractedAt` 2026-10-01T12:00:00+00:00, `count` 76, `methodologyVersion` "1.0"; `scope`: "TJMG, TJRJ e TJSP", "cível" |
| `Lists_the_judged_themes_without_a_search_term` | `GET /api/themes` | `total` 3 and the keys 1, 2 and 3 |
| `Returns_the_detail_of_the_theme_found_by_search` | `GET /api/themes/1` | name, `caseCount` 40, `judgedCount` 40, `courtCount` 2, period, last decision, the first sentence of `summary.lead` and `count` 40 in the provenance |
| `Answers_not_found_for_an_unknown_theme_key` | `GET /api/themes/999999` | 404 with `detail` "Tema não encontrado." |
| `Compares_each_panel_with_the_appeals_of_its_court` | `GET /api/themes/1/panels` | `basis`; TJSP with `n` 26 and `percentage` 0.5385; the 3ª Câmara with `n` 6, `percentage` 1 and `distanceInPoints` 46.2 |
| `Flags_only_the_panels_twenty_points_away_from_five_judged_appeals_up` | same endpoint | the `rule` (20 points, at least 5 judged) and the `divergent` flag of each chamber |
| `Leaves_a_single_judgment_and_the_bodies_that_are_not_panels_outside_the_panels` | same endpoint | only the 4 chambers with 2 or more judgments; the chamber with 1 judgment, the "1ª Vara Cível" and the unnamed body stay out; `outsidePanels` 4 |
| `Answers_not_found_for_an_unknown_theme_key` | `GET /api/themes/999999/panels` | 404 with `detail` "Tema não encontrado." |

### The smoke in `Acceptance`

1. The CI front's steps start, on a `windows-2025` runner, PostgreSQL, the API as a Windows
   service, the sample load and the frontend on IIS, on port 8080.
2. `Check the frontend and the API through IIS` (over HTTP, no browser) and `Check the API
   responses against the frontend contract` run.
3. `Run the end-to-end smoke`: Playwright opens the Edge already on the runner, without downloading
   a browser, and runs `smoke.spec.ts` against `http://127.0.0.1:8080`.
4. On failure, `Upload the end-to-end smoke report` uploads `smoke-report-<sha>`.
5. In the Backend, the k6 load test runs after the smoke.

What the smoke checks, in this order:

| Step | Action | Checks |
| --- | --- | --- |
| Search | opens `/`, types `cobranca de divida` in the "Tema do caso" field and clicks "Buscar" | the `/busca?q=` URL |
| List | none | the "Temas" list has at least one visible link; keeps the title of the first one |
| Detail | clicks the first theme | the `/tema/<number>` URL and an `h1` with exactly the kept title |
| First tab | none | in the "Abas do tema" list, the "Resumo" tab selected (`aria-selected="true"`) |
| Tab switch | clicks "Base analítica" | the URL with `aba=base`, the tab selected and a visible panel |
| Back | clicks "Resumo" | the URL with `aba=resumo`, the tab selected and a visible panel |

The `Check the frontend and the API through IIS` step is still there: it checks over HTTP the home
screen, the theme page, the search and the detail. The smoke checks what it cannot reach: the
rendered list, the click on the theme and the tab switch.

## Decisions

### Disposable PostgreSQL 16 in the API integration tests (DVP-36)

- **Context:** the Moq tests do not catch SQL, view or mapping errors.
- **Alternatives:** not recorded in the issue or the PR.
- **Why:** it is the same engine as the client's, with ICU `pt-BR`, `unaccent` and `pg_trgm`, which
  the search uses. An in-memory database has neither those extensions nor that collation, and a
  shared database would make one test depend on another's data.
- **Consequences:** it needs Docker (or Podman) on the machine and on the runner. The image is
  `postgres:16` with no pinned minor version, while `Acceptance` uses 16.15.

### Two API test projects, one with a database and one with Moq

- **Context:** test the API behavior fast and without Docker, and the SQL with real data.
- **Alternatives:** not recorded.
- **Why:** each project runs in its own job. `Backend checks` stays fast and without Docker, and the
  database stays in `Database checks` (DVP-15).
- **Consequences:** a new endpoint usually has a test in both. The rule: if what is checked depends
  on the SQL, the data or the migrations, it goes in `Ratio.Api.IntegrationTests`; if it depends
  only on what the API does with what the reader returns (status, validation, format, error, 503),
  it goes in `Ratio.Api.Tests`.

### No reader replaced in `Ratio.Api.IntegrationTests` (DVP-36)

- **Context:** a mock would hide exactly what is being tested.
- **Alternatives:** none.
- **Why:** the test goes through the whole chain: controller, application, Dapper reader and
  PostgreSQL.
- **Consequences:** an error in any layer fails the test. The failure message shows the field, not
  the layer.

### The API applies the migrations on its own startup, in the tests too (DVP-36)

- **Context:** on the client's server, the migrations run when the service starts.
- **Alternatives:** the test running `DatabaseMigrator` directly.
- **Why:** it reproduces the client's startup and tests the initialization along with it.
- **Consequences:** each test pays for the full migration of an empty database.

### The `Acceptance` sample load in the tests too (DVP-36)

- **Context:** the tests need known data.
- **Alternatives:** not recorded.
- **Why:** a single data set for both levels, the integration test and `Acceptance`.
- **Consequences:** the assertions use this load's numbers, and changing the load means updating
  the tests ([Update the tests when the sample load
  changes](#update-the-tests-when-the-sample-load-changes)). The load has no second-instance
  appeals or judging bodies, so the panel tests insert their own data on top.

### Check exact values, not just the format (DVP-37 and DVP-38)

- **Context:** a SQL change can keep the response format and change the number.
- **Alternatives:** none.
- **Why:** the issue asks that a SQL or mapping change that breaks a field turn the PR red.
- **Consequences:** the tests also break with legitimate changes to the load or the rule.

### A new database per test

- **Context:** isolation between tests.
- **Alternatives:** none.
- **Why:** each test creates its own `ratio_<guid>`, and none sees another's data.
- **Consequences:** it costs time. The container is reused within the class.

### The panel tests follow the chamber rule (DVP-38)

- **Context:** the D-44 chamber and divergence rule.
- **Alternatives:** none.
- **Why:** only a collegiate body counts as a chamber, a chamber with 1 judgment is left out, and a
  divergent one is 20 points or more away from its court, from 5 judged appeals up.
- **Consequences:** the panel tests break if the rule changes.

### Playwright for the smoke (DVP-14)

- **Context:** `Acceptance` only checked over HTTP. A browser was missing for the list, the click
  and the tabs.
- **Alternatives:** no comparison was recorded.
- **Why:** it runs the flow in a real browser, uses the Edge already installed and reads the
  address from an environment variable, like `test:contract`.
- **Consequences:** a new dependency in `API5-Frontend`, which changes `package-lock.json` along
  with it.

### Edge as the smoke's default browser (DVP-14)

- **Context:** `Acceptance` runs on Windows (`windows-2025`), and so does the client's server.
- **Alternatives:** downloading Playwright's Chromium (`npx playwright install`).
- **Why:** Edge is already on the runner and is a server prerequisite: the
  [Deploy](../deploy/README.md) installer checks its version. Neither needs to download a browser.
- **Consequences:** on Linux, without Edge, Chromium has to be installed and
  `SMOKE_BROWSER=chromium` used.

### The smoke's address only through `SMOKE_BASE_URL` (DVP-14)

- **Context:** the same smoke runs on the runner and on homologation, and the homologation address
  cannot be in the repository.
- **Alternatives:** none.
- **Why:** whoever runs it gives the address. Without it, Playwright stops with a clear message.
- **Consequences:** there is no automatic run against homologation: someone runs it by hand.

### The smoke lives in `API5-Frontend`, outside `src/` (DVP-14)

- **Context:** the test is about the screen, and both `Acceptance` workflows already check out the
  frontend.
- **Alternatives:** none.
- **Why:** it stays next to the screen's code. Outside `src/`, it is not in Vitest, Sonar or the
  coverage.
- **Consequences:** both `Acceptance` workflows run the smoke, so a PR in either repository tests
  the whole flow.

### The smoke runs after the contract test and before k6 (DVP-14)

- **Context:** the order of the `Acceptance` steps.
- **Alternatives:** none.
- **Why:** if the API or the contract already failed, the smoke does not even run. And a broken
  flow fails before k6, which takes almost 2 minutes.
- **Consequences:** none.

### Fixed search term, `cobranca de divida` (DVP-14)

- **Context:** the smoke needs a theme that exists.
- **Alternatives:** none.
- **Why:** it is the same term as the HTTP checks, `test:contract` and k6, and it exists in the
  sample load.
- **Consequences:** if the load no longer has that theme, the smoke breaks along with the others.

### The smoke went in without a red `test:` commit first (DVP-14)

- **Context:** the team's TDD rule asks for the red test before the implementation.
- **Alternatives:** none.
- **Why:** the smoke covers screens that already existed and passes on the first run.
- **Consequences:** the smoke commit is `test:`, with no `feat:` after it.

## How to

### Run the API tests on your own computer

**When:** before opening the PR, or to reproduce a CI failure.

**Before you start:** the .NET SDK `10.0.401` (from `global.json`); Docker running, or Podman with
the Docker API exposed (only for `Ratio.Api.IntegrationTests`). The first time, Testcontainers
downloads the `postgres:16` image.

1. Check the SDK, in the `Ratio/` folder:
   ```
   dotnet --version
   ```
   Expected output: `10.0.401`. If the SDK is in `~/.dotnet`:
   `export PATH="$HOME/.dotnet:$PATH" DOTNET_ROOT="$HOME/.dotnet"`.
2. Only with rootless Podman:
   ```
   systemctl --user start podman.socket
   export DOCKER_HOST=unix:///run/user/$UID/podman/podman.sock TESTCONTAINERS_RYUK_DISABLED=true
   ```
3. The Moq tests:
   ```
   dotnet test Ratio.Api.Tests/Ratio.Api.Tests.csproj -c Release
   ```
   Expected output: `Passed! - Failed: 0, Passed: 152`, in about 8 seconds.
4. The database tests:
   ```
   dotnet test Ratio.Api.IntegrationTests/Ratio.Api.IntegrationTests.csproj -c Release
   ```
   Expected output: `Passed! - Failed: 0, Passed: 30`, in under a minute.
5. Only one set of tests, with `--filter`. Example, the search, detail and panel tests:
   ```
   dotnet test Ratio.Api.IntegrationTests/Ratio.Api.IntegrationTests.csproj -c Release --filter "FullyQualifiedName~HealthControllerTests|FullyQualifiedName~Controllers.ThemesControllerTests|FullyQualifiedName~ThemePanelsControllerTests"
   ```
   Expected output: `Passed: 11`.
6. The same command as the `Backend checks` job:
   ```
   dotnet test Ratio.slnx --configuration Release --settings coverage.runsettings --filter "FullyQualifiedName!~Ratio.Infrastructure.Tests&FullyQualifiedName!~Ratio.Api.IntegrationTests"
   ```

**How to check:** exit code 0. With Podman, `podman ps` shows `postgres:16` during the run and does
not show it afterwards.

**How to undo:** nothing to undo. To turn off the Podman socket:
`systemctl --user stop podman.socket`.

### Write a new endpoint test against the database

**When:** the behavior depends on the SQL, the view, the migrations or the data.

**Before you start:** the tests running on your own computer; a task branch created from `us*`.
`ThemesControllerTests` is the model.

1. Create `Ratio/Ratio.Api.IntegrationTests/Controllers/<Name>ControllerTests.cs`:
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
2. Keep the order: `CreateClient()` before `LoadSampleAsync()`, because it is the API startup that
   creates the schema.
3. If the sample does not have the data the test needs, run your own SQL after
   `LoadSampleAsync()` with `NpgsqlDataSource.Create(...)` and end with the `REFRESH MATERIALIZED
   VIEW` of the affected views. The model is `ThemePanelsControllerTests`.
4. Give the test an English name that describes the behavior in one sentence. Check the exact
   values of the load, not just the format, and do not write comments in the code.
5. Run it and watch the test fail for the right reason. Commit `test: ...` (subject line only, in
   English). Implement and commit `feat: ...`.
6. Open the task PR to `us*`.

**How to check:** in the PR, the `Database checks` check green and, in the log of the `Run API
integration tests with disposable PostgreSQL` step, a higher test total.

**How to undo:** `git revert <sha>` of the commits.

### Write a new Moq test

**When:** the behavior is what the API does with what the reader returns: status, validation, JSON
format, 404, 503 or observability.

**Before you start:** a task branch created from `us*`. The model is
`Ratio.Api.Tests/Controllers/ThemePanelsControllerTests.cs`.

1. Create the class in `Ratio/Ratio.Api.Tests/Controllers/` with `IClassFixture<ApiFactory>` and
   `private readonly HttpClient _client = factory.CreateClient();`.
2. If the reader is new, add to `ApiFactory` the property
   `public Mock<INewReader> NewReader { get; } = new();` and
   `services.AddSingleton(NewReader.Object);` in `ConfigureTestServices`.
3. In the test, set up the mock with
   `factory.<Reader>.Setup(reader => reader.Method(..., It.IsAny<CancellationToken>())).ReturnsAsync(...)`,
   call the endpoint and check the response.
4. Since the `ApiFactory` is shared by the class, use different keys in each test (for example, 412
   and 999) so one `Setup` does not interfere with another.
5. Red `test:` commit, then `feat:`.

**How to check:** the `Backend checks` check green and a higher `Ratio.Api.Tests` total.

**How to undo:** `git revert <sha>`.

### Update the tests when the sample load changes

**When:** someone changed `acceptance/sample-load.sql`, for example because of a new migration, a
new theme or a new view.

**Before you start:** the tests running on your own computer.

1. Run the whole `Ratio.Api.IntegrationTests`.
2. For each failing assertion, look up the new value in the load (counts, the provenance `count`,
   period, theme keys) and update the test.
3. If the load got a new materialized view, it needs the `REFRESH` at the end of the file. Without
   it, the endpoint reads an empty view.
4. The same load runs in `Acceptance`. Tell the CI front (`victorgsnogueira`) if something changed
   that the `Check the frontend and the API through IIS` step checks.

**How to check:** `Passed: 30` (or the new total) on your own computer and `Database checks` green.

**How to undo:** `git revert <sha>`.

### Run the smoke against homologation or locally

**When:** after installing a version on homologation, or to reproduce a smoke failure in
`Acceptance`.

**Before you start:** a machine that reaches the server, with `API5-Frontend` cloned; Node
`24.15.0` or newer, below 25 (`ratio/.node-version`), and npm `11.12.1`; Edge installed, or
Playwright's Chromium (step 3); Ratio's address. The homologation one is with the Deploy front and
does not go into the repository.

1. Install the dependencies:
   ```
   cd API5-Frontend/ratio
   npm ci
   ```
2. Go to the screen's folder: `cd apps/web`.
3. Only without Edge (Linux): download Chromium, about 126 MiB in `~/.cache/ms-playwright`, and use
   `SMOKE_BROWSER=chromium` in step 4:
   ```
   npx playwright install chromium
   ```
4. Run the smoke:
   ```
   SMOKE_BASE_URL=<Ratio address> npm run test:smoke
   ```
   In PowerShell:
   ```
   $env:SMOKE_BASE_URL = '<Ratio address>'; npm run test:smoke
   ```
   Expected output: `✓ 1 e2e/smoke.spec.ts:5:1 › goes from the search to the detail of a theme and
   switches its tabs` and `1 passed`.

To run against the local screen: the API on `http://127.0.0.1:5000` with the load, `npm run dev`
with `VITE_API_URL` pointing to it (template in `.env.example`), and
`SMOKE_BASE_URL=http://localhost:5173`.

**How to check:** exit code 0. On failure, `npx playwright show-report` opens the report, and the
trace and the screenshot are in `test-results/e2e/`.

**How to undo:** nothing to undo: the smoke only reads. To delete the reports, remove the
`playwright-report/` and `test-results/e2e/` folders.

### Understand a test failure in CI

**When:** a test check turned red on the PR.

**Before you start:** read access to the repository and, for the commands, `gh` authenticated.

1. On the PR, see which check failed: `Backend checks` (Moq) or `Database checks` (database).
2. Open the log of the `Run application tests` or `Run API integration tests with disposable
   PostgreSQL` step. xUnit shows `[FAIL]`, the test name and the assertion (`Expected` and
   `Actual`).
3. If the failure is in `Database checks` but in the `Ratio.Infrastructure.Tests` step, it belongs
   to the Database front: the API step does not even run.
4. To see only what failed and download the artifacts (`.trx` and coverage):
   ```
   gh run view <id> -R Concord-API/API5-Backend --log-failed
   gh run download <id> -R Concord-API/API5-Backend
   ```
5. Reproduce on your own computer with the test's `--filter`.
6. If the failure is in `Acceptance`, `Run the end-to-end smoke` step, the log shows the
   `smoke.spec.ts` step that failed. Download `smoke-report-<sha>`, open it with
   `npx playwright show-report <folder>/playwright-report` and look at the trace in
   `test-results/e2e/`. Reproduce with the local smoke, on the same commit.

**How to check:** the test passes on your own computer and the check turns green after the push.

**How to undo:** does not apply: read only.

## How to tell it is working

- The `Backend checks` and `Database checks` checks green on PRs and on pushes to `main` of
  `API5-Backend`.
- In the CI log, in the `us0` run of Dec 3, 2026:
  - `Ratio.Api.Tests`: `Passed: 152`, in 4 seconds;
  - `Ratio.Api.IntegrationTests`: `Passed: 30`, in 14 seconds.
- The 30 cases of `Ratio.Api.IntegrationTests`, per class: `HealthControllerTests` 2,
  `ThemesControllerTests` 5, `ThemePanelsControllerTests` 4, `CasesControllerTests` 3,
  `ThemeCitationTests` 6, `ThemeExportControllerTests` 4, `DatabaseTracesTests` 5 and
  `WarehouseMetricsStartupTests` 1.
- The whole `Database checks` job, with the Database front's tests, took between 1 min 40 s and
  3 min 20 s in the runs of Nov 29 and Dec 3, 2026.
- The `backend-test-results-<sha>` and `backend-database-test-results-<sha>` artifacts on every
  run, with `.trx` and coverage.
- The projects' coverage in SonarQube Cloud (project `Concord-API_API5-Backend`).
- Smoke in `Acceptance`: the `Run the end-to-end smoke` step green and `Upload the end-to-end smoke
  report` skipped. In the DVP-14 PRs, on Dec 3, 2026, the step took about 8 seconds in both
  repositories.

## Known issues

| Symptom | Cause | What to do |
| --- | --- | --- |
| `A compatible .NET SDK was not found. Requested SDK version: 10.0.401` | the terminal uses another SDK, such as the system one | install 10.0.401 or put it on the `PATH` ([Run the API tests](#run-the-api-tests-on-your-own-computer), step 1) |
| Testcontainers: "Docker is either not running or misconfigured" | no Docker, or Podman without the Docker API socket, or `DOCKER_HOST` not set in the terminal | start Docker; with Podman, step 2 of [Run the API tests](#run-the-api-tests-on-your-own-computer) |
| Podman socket on a long path: `bind: invalid argument` | the path goes over the system's Unix socket limit | use the default socket, `/run/user/$UID/podman/podman.sock` |
| Testcontainers' Ryuk helper container does not work with rootless Podman | cause not identified | `TESTCONTAINERS_RYUK_DISABLED=true`. The tests already dispose of the containers they create |
| The first run takes much longer | download of the `postgres:16` image and compilation | pull the image beforehand: `docker pull postgres:16` or `podman pull docker.io/library/postgres:16` |
| An integration test fails after a change to the sample load | the assertions use the load's numbers | [Update the tests when the sample load changes](#update-the-tests-when-the-sample-load-changes) |
| The endpoint returns an empty list only in the test | materialized view not refreshed after the test's SQL | `REFRESH MATERIALIZED VIEW` at the end of the extra SQL |
| The smoke stops at the start with `Set SMOKE_BASE_URL to the address of the running Ratio.` | `SMOKE_BASE_URL` not set | set the variable |
| On Linux, Playwright does not find `msedge` | the default is Edge, which is not installed | `npx playwright install chromium` and `SMOKE_BROWSER=chromium` |
| The smoke fails at `toHaveURL(/\/busca\?q=/)` or does not find the "Temas" list | the API does not answer or has no load, and the search returns no theme | check at the same address that `/health/ready` answers `status` "Pronto" |
| The smoke does not find a field, button or tab by name | a screen text changed ("Tema do caso", "Buscar", "Temas", "Abas do tema", "Resumo", "Base analítica") | update `smoke.spec.ts` in the same PR that changes the screen |
| `npm test` starts running `e2e/smoke.spec.ts` and fails | someone removed `e2e/**` from the Vitest `exclude` in `vite.config.ts` | put the exclusion back: the smoke belongs to Playwright, not Vitest |

## Carrying on

**Left halfway:**

- **Smoke (DVP-14):** it is in `us0` of both repositories ([Backend
  #214](https://github.com/Concord-API/API5-Backend/pull/214) and [Frontend
  #140](https://github.com/Concord-API/API5-Frontend/pull/140)). Still missing:
  - the merge into `main` ([Backend #216](https://github.com/Concord-API/API5-Backend/pull/216) and
    [Frontend #141](https://github.com/Concord-API/API5-Frontend/pull/141));
  - the first run against homologation. The network access and the server address are missing,
    and it is not known whether the load there has the `cobranca de divida` theme.

**Endpoints with no test in `Ratio.Api.IntegrationTests`** (they only have Moq tests):

- `GET /api/themes/{key}/precedents`;
- `GET /api/themes/{key}/rulings`;
- `GET /api/themes/{key}/cases`: `ThemeExportControllerTests` uses it to compare with the export,
  but it has no test of its own against the database;
- `GET /health`: only used as a wait, with no assertion.

**Accepted limitations:**

- The API tests run on Linux, with PostgreSQL in a container. Windows, IIS and the Windows service
  are covered by `Acceptance`.
- The image is `postgres:16` with no pinned minor version; `Acceptance` uses 16.15.
- `PostgresFixture` is duplicated in `Ratio.Api.IntegrationTests` and
  `Ratio.Infrastructure.Tests`.
- The sample load is small and handwritten. It is not the load generated by the Pipeline.
- The smoke walks a single path: the first theme of the `cobranca de divida` search. It does not
  cover filters, the case page or the export, and it does not check the content of the tabs, only
  that the tab is selected and the panel shows up.
- Against homologation, the smoke only runs by hand.

**Suggested improvements:**

- Run the smoke against homologation without depending on someone, with a script like the k6
  `Invoke-LoadTest.ps1` or with a workflow, and the address kept out of the repository.
- Integration tests for `precedents`, `rulings` and `cases`.
- Pin the image to `postgres:16.15`, the same as `Acceptance`.
- A single `PostgresFixture` for both projects.

**Access for whoever takes over:**

- Write access to `API5-Backend` and `API5-Frontend` (PRs to `us*`).
- Member of the `code-reviewers` team, to approve PRs to `main`.
- Read access to SonarQube Cloud, organization `concord-api`, to see the coverage.
- For the smoke against homologation: network access to the server and its address, from the
  Deploy front.

## References

**Tasks and PRs:**

| Task | PRs |
| --- | --- |
| [DVP-36](https://github.com/Concord-API/API-5/issues/289) Run the API against a disposable PostgreSQL in the integration tests | [Backend #109](https://github.com/Concord-API/API5-Backend/pull/109) |
| [DVP-37](https://github.com/Concord-API/API-5/issues/290) Test the theme search and detail endpoints against the sample load | [Backend #110](https://github.com/Concord-API/API5-Backend/pull/110) |
| [DVP-38](https://github.com/Concord-API/API-5/issues/291) Test the theme panels endpoint against the sample load | [Backend #117](https://github.com/Concord-API/API5-Backend/pull/117) |
| [DVP-14](https://github.com/Concord-API/API-5/issues/183) Add the end-to-end smoke test from search to theme detail | [Backend #214](https://github.com/Concord-API/API5-Backend/pull/214) and [Frontend #140](https://github.com/Concord-API/API5-Frontend/pull/140) to `us0`; [Backend #216](https://github.com/Concord-API/API5-Backend/pull/216) and [Frontend #141](https://github.com/Concord-API/API5-Frontend/pull/141) to `main` |
| [DVP-39](https://github.com/Concord-API/API-5/issues/292) Document where the API integration tests live and which CI job runs them | closed as not planned; replaced by this doc ([DVP-83](https://github.com/Concord-API/API-5/issues/413)) |

**Related tasks from other fronts:** DVP-15, database job
([Backend #83](https://github.com/Concord-API/API5-Backend/pull/83), `JoaoBaranov`); DVP-03,
`Acceptance` ([Backend #73](https://github.com/Concord-API/API5-Backend/pull/73),
`victorgsnogueira`); DVP-13, homologation ([issue #182](https://github.com/Concord-API/API-5/issues/182),
`victorgsnogueira` and `IsaacOliveiraSouza`). `acceptance/sample-load.sql` was created by
`victorgsnogueira` on Oct 20, 2026 and adjusted by him and by `JoaoBaranov` on Oct 22, 2026.

**Docs of the other fronts:** [CI](../ci/README.md), [Deploy](../deploy/README.md),
[Monitoring](../monitoring/README.md) and [Database](../database/README.md).

**Official documentation:**

- [.NET](https://learn.microsoft.com/dotnet/core/tools/dotnet-test) SDK 10.0.401: `dotnet test`.
- [Integration tests in ASP.NET Core](https://learn.microsoft.com/aspnet/core/test/integration-tests):
  `WebApplicationFactory`, `Microsoft.AspNetCore.Mvc.Testing` 10.0.0.
- [xUnit](https://xunit.net/docs/shared-context) 2.9.3: `IClassFixture` and `IAsyncLifetime`.
- [Moq](https://github.com/devlooped/moq) 4.20.72.
- [Testcontainers for .NET](https://dotnet.testcontainers.org/modules/postgres/) 4.7.0, PostgreSQL
  module.
- [coverlet](https://github.com/coverlet-coverage/coverlet) 6.0.4.
- [PostgreSQL 16](https://www.postgresql.org/docs/16/).
- [Podman](https://docs.podman.io/en/latest/markdown/podman-system-service.1.html) with the
  Docker-compatible API.
- [Playwright Test](https://playwright.dev/docs/intro) 1.65.1 and
  [browser channels](https://playwright.dev/docs/browsers) (`msedge`, `chromium`).
