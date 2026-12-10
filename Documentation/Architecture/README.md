# Architecture

This documentation describes the architecture of Ratio: the parts that make up the system, where each
one runs, how the data travels from the public sources to the user's screen and why the system was
built this way. It is the starting point for anyone who joins the project.

The content follows the levels of the C4 model, from the system context down to the layers of each
repository, and records the architecture decisions in the ADR format. Subjects that already have
their own documentation, such as the ETL and the deploy, appear in summary, with a link to the full
doc.

See the portuguese(br) version [here](../pt_br/Architecture/README.md).

| | |
| --- | --- |
| Repositories | [API-5](https://github.com/Concord-API/API-5) (documentation), [API5-Backend](https://github.com/Concord-API/API5-Backend), [API5-Frontend](https://github.com/Concord-API/API5-Frontend), [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) |
| Based on | the C4 model (Brown) for the zoom levels and ADR (Nygard) for the decisions |
| Updated on | Dec 9, 2026, checked against `main` in all four repositories |

## Contents
- [1. What Ratio is](#1-what-ratio-is)
- [2. Context](#2-context)
- [3. Containers](#3-containers)
  - [The path of the data](#the-path-of-the-data)
  - [The path of a request](#the-path-of-a-request)
- [4. Inside each repository](#4-inside-each-repository)
  - [API5-Backend](#api5-backend)
  - [API5-Frontend](#api5-frontend)
  - [API5-Pipeline](#api5-pipeline)
  - [Where to change what](#where-to-change-what)
- [5. Architecture decisions](#5-architecture-decisions)
- [6. How the code reaches the client](#6-how-the-code-reaches-the-client)
- [7. Where to start](#7-where-to-start)
  - [Reading order](#reading-order)
  - [Running it on your machine](#running-it-on-your-machine)
- [8. Domain glossary](#8-domain-glossary)
- [Bibliography](#bibliography)

## 1. What Ratio is

Ratio answers a question lawyers and judges ask: **how are the courts deciding on this topic?** The
user describes the case in their own words and gets the related legal topics, ordered by the
strength of the understanding. Each topic shows how often the claim is upheld, in which courts and
panels, how that changed year by year, which cases and rulings are behind the numbers, which
precedents bind the courts and which legal scholarship to cite.

Three product rules run through the whole architecture:

- **Every number is traceable.** Every number shows its source and extraction date, and none is
  computed in the dark or made up.
- **Missing data is explained.** When data is missing, the screen says what is missing and why,
  instead of showing an empty field or a plausible value.
- **Civil matter only,** from TJSP, TJRJ, TJMG, STJ and STF. Criminal cases are not loaded.

The backlog, the acceptance criteria and the requirements are in the [README](../../README.md) and
in [Requirements](../Requirements/functional-requirements.md).

## 2. Context

The first C4 level shows Ratio as a single box, with the people and the systems it talks to.

```mermaid
flowchart TD
    U(["User<br/>lawyer or judge"]) -->|"searches topics in the browser"| R["Ratio"]
    TI(["Client IT"]) -->|"installs versions, applies loads<br/>and follows the monitoring"| R
    T(["Concord team"]) -->|"develops, builds the loads<br/>and publishes the versions"| R
    R -->|"collects cases, precedents,<br/>rulings and scholarship"| F["Public sources<br/>DataJud, STJ open data,<br/>TJSP e-SAJ, DOAJ, SciELO, OAI-PMH"]
    R -->|"code, CI and releases"| GH["GitHub"]
```

| Who or what | Role |
| --- | --- |
| User | Searches topics and reads the numbers. Read only: Ratio has no sign-up and no screen that writes data |
| Client IT | Runs everything on the client's server: the installation, the version switch, applying the load and the monitoring |
| Concord team | Develops the system, runs the collection on our side and delivers versions and loads. Has no access to the client's server |
| Public sources | Where the data comes from. CNJ's [DataJud](https://datajud-wiki.cnj.jus.br/) is the only source of decisions that count in the metrics; the others bring precedents, rulings, case data and scholarship. The full list is in the [ETL doc](../Data/etl-documentation.md#2-data-sources-extract) |
| GitHub | Holds the code of the four repositories, runs the CI and publishes the releases of the API, the website and the load |

## 3. Containers

The second C4 level opens the Ratio box. A container, in C4, is anything that runs or stores data on
its own: a website, an API, a database, a command-line program.

```mermaid
flowchart TD
    F["Public sources"] --> P

    subgraph TIME["On the team's side"]
        P["Pipeline<br/>Python 3.12"] --> BC[("Load database<br/>PostgreSQL 16<br/>raw, staging, etl, dw")]
    end

    P -->|"load file"| GH["GitHub Releases"]
    CI["GitHub Actions"] -->|"API and website zips"| GH
    GH -->|"secondary machine writes<br/>to the ratio-entrada folder"| SRV

    subgraph SRV["Client's server: Windows Server"]
        IIS["IIS<br/>React website and reverse proxy"] -->|"/api and /health"| API["API .NET 10<br/>RatioApi-A and RatioApi-B services"]
        API -->|"reads the dw and applies<br/>the migrations on startup"| DB[("PostgreSQL 16<br/>dw and migrations")]
        API -.->|"metrics, logs and traces"| MON["Monitoring<br/>Alloy, Prometheus, Loki,<br/>Tempo and Grafana"]
    end

    N(["User's browser"]) --> IIS
```

| Container | Where it runs | What it does | Repository |
| --- | --- | --- | --- |
| Website | IIS on the client's server | React pages, static files only. Calls the API at the same address as the website, under `/api` | [API5-Frontend](https://github.com/Concord-API/API5-Frontend) |
| IIS | Client's server, port 80 | Serves the website and forwards `/api/*` and `/health*` to the API (URL Rewrite and ARR). Publishes Grafana under `/monitoramento/` | rules in [`deploy/web.config`](https://github.com/Concord-API/API5-Backend/blob/main/deploy/web.config) in API5-Backend |
| API | Client's server, as a Windows service, on `127.0.0.1` only | Answers the website's requests by reading the `dw`. Applies the database migrations on startup. There are two services, one per slot of the version switch | [API5-Backend](https://github.com/Concord-API/API5-Backend) |
| Client database | PostgreSQL 16 provided by the client | Holds the `dw`, the dimensional model with the fact, the dimensions and the materialized views, and the `migrations.schema_versions` journal | structure in the API5-Backend migrations |
| Monitoring | Client's server | Alloy receives the API telemetry and collects Windows, IIS and PostgreSQL. Prometheus stores metrics, Loki stores logs, Tempo stores traces and Grafana shows it all | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) in API5-Backend |
| Pipeline | Machine of whoever on the team runs the collection | Collects from the sources, transforms, builds the `dw` in the load database and exports the load file | [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) |
| Load database | The team's PostgreSQL 16 | The Pipeline's working database: `raw` (what came from the sources), `staging` (flattened), `etl` (the theme registry) and the built `dw`. Only the `dw` goes to the client | — |
| GitHub | Cloud | Repositories, CI (GitHub Actions) and releases: `ratio-api-<tag>-win-x64.zip`, `ratio-web-<tag>.zip` and the `load-<date>-<schema version>` load | all four |

Who takes care of each part of the operation is in the [DevOps doc](../DevOps/README.md#fronts).

### The path of the data

The data does not reach the client through a connection between databases. It travels as **a load
file**, built on our side and applied by the client's IT.

1. **Collection.** The Pipeline downloads from the sources and stores the content as it came in the
   `raw` schema of the load database. Collecting again never duplicates anything.
2. **Transformation.** The Pipeline flattens the cases into `staging`, builds dimensions, fact and
   bridges in the `dw`, groups subjects into themes, links scholarship, precedents and rulings to
   the themes, writes the sentences of each theme and checks integrity. Any failed integrity check
   stops the load.
3. **Export.** The Pipeline writes `ratio-load.sql` and a manifest. The file only works on a
   database at the same schema version it was built for.
4. **Publishing.** `python -m pipeline.publish` creates the `load-YYYYMMDD-V0NN` release in
   API5-Pipeline, with the zip and its hash.
5. **Applying.** On the server, the IT runs the file with `psql`. In a single transaction, it
   empties the whole `dw`, writes the new data and refreshes the materialized views. If anything
   fails, the database keeps the previous data.
6. **Reading.** The API reads the `dw` and returns JSON to the website.

The details of each step are in the [ETL doc](../Data/etl-documentation.md#4-data-load-load), and the
`dw` model is in the [dimensional model](../Data/dimensional-model.svg).

### The path of a request

Example: a search for "plano de saúde negou cirurgia".

1. The website calls `GET /api/themes?q=plano de saúde negou cirurgia`, at the same address it was
   opened from.
2. IIS forwards the call to the API of the active slot, on `127.0.0.1`.
3. `ThemesController` validates the parameters and asks `IThemeSearchReader` for the themes.
4. The reader, in Infrastructure, calls the `dw.search_themes` database function with Dapper. The
   search uses Portuguese text, without accents, with synonyms, and orders by the strength of the
   understanding.
5. The API adds what does not come from the database, such as the declared scope, and returns JSON.
6. The website checks the shape of the response with a `zod` schema and draws the list.

The topic page takes the same path with `GET /api/themes/{key}` and one call per block: `/panels`,
`/cases`, `/precedents`, `/rulings` and `/export` (CSV). The data of a case comes from
`GET /api/cases/{number}`. Every route is a `GET`.

## 4. Inside each repository

The third C4 level opens each container. Here it stays at the level of folders and layers, which is
what is needed to know where to change things.

### API5-Backend

.NET 10 (SDK pinned in [`global.json`](https://github.com/Concord-API/API5-Backend/blob/main/global.json)),
C#, Dapper and Npgsql to read the database, DbUp for the migrations, Serilog for the logs and
OpenTelemetry for metrics and traces. The solution is in
[`Ratio/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio) and follows layers, with
dependencies always pointing inwards:

```mermaid
flowchart TD
    API["Ratio.Api<br/>controllers, hosting, observability"] --> APP["Ratio.Application<br/>contracts and database-free rules"]
    API --> INF["Ratio.Infrastructure<br/>Dapper readers and migrations"]
    INF --> APP
    APP --> DOM["Ratio.Domain"]
```

| Project | What it has | Main folders |
| --- | --- | --- |
| `Ratio.Api` | The HTTP entry point. Validates the parameters and returns errors in Portuguese in the ProblemDetails format. Sets CORS to `GET` only, runs as a Windows service, applies the migrations on startup (`DatabaseMigrationService`) and sends logs, metrics and traces | `Controllers/`, `Hosting/`, `Observability/` |
| `Ratio.Application` | The read contracts (`I*Reader`) and the records the API returns. Also the rules that do not depend on the database: missing-data blocks, panel divergence, citation, declared scope and the export CSV | `Abstractions/`, `Unavailable/`, `Panels/`, `Citations/`, `Coverage/`, `Cases/` |
| `Ratio.Infrastructure` | Implements the readers with SQL over the `dw`. Caches what only changes with a new load: the API checks the date of the published load every 60 s and drops the cache when it changes. Also holds the `DatabaseMigrator` (DbUp) and the `V0NN__*.sql` scripts | `Persistence/`, `Migrations/Scripts/` |
| `Ratio.Domain` | Exists in the solution, but is empty today. The rules live in `Ratio.Application` and, the ones that depend on the data, in the database | — |

The rest of the repository:

| Folder | What it has | Doc |
| --- | --- | --- |
| `Ratio/*.Tests`, `Ratio/Ratio.Api.IntegrationTests` | Unit tests (xUnit and Moq) and integration tests against a real PostgreSQL in a container (Testcontainers) | [Tests](../DevOps/tests/README.md) |
| `acceptance/` | `sample-load.sql`, the hand-written sample load, and the k6 load test | [CI](../DevOps/ci/README.md), [Monitoring](../DevOps/monitoring/README.md) |
| `deploy/` | The send, install and roll-back scripts, and the IIS `web.config` template | [Deploy](../DevOps/deploy/README.md) |
| `observability/` | The scripts and settings of the monitoring stack | [Monitoring](../DevOps/monitoring/README.md) |

A large part of the product logic lives in the database, not in C#. The search (`dw.search_themes`,
`dw.top_themes`), the strength score and the numbers by court, panel, year and instance are
functions and materialized views created by the migrations. The API reads these ready-made results
and builds the response. [Decision 4](#4-the-heavy-computation-is-ready-in-the-database) explains why.

### API5-Frontend

React 19, TypeScript, Vite, TanStack Router for the routes, TanStack Query for the API calls, `zod`
to check every response, Tailwind and shadcn/ui components. It is a monorepo with npm workspaces and
Turborepo, in [`ratio/`](https://github.com/Concord-API/API5-Frontend/tree/main/ratio):

| Folder | What it has |
| --- | --- |
| `apps/web` | The website |
| `packages/ui` | The base components (shadcn/ui), imported as `@workspace/ui` |

Inside [`apps/web/src`](https://github.com/Concord-API/API5-Frontend/tree/main/ratio/apps/web/src):

| Folder | What it has |
| --- | --- |
| `routes/` | One file per address: `/` (home and search), `/busca` (results), `/tema/$key` (topic page, with the `resumo` and `base` tabs), `/processo/$numero` (case data) and `/limitacoes`. The `routeTree.gen.ts` route tree is generated by the Vite plugin and is not edited by hand |
| `features/` | The screens, by subject: `search`, `results`, `theme`, `case` and `limitations` |
| `api/` | One file per API resource, with the call and the `zod` schema of the response. If the API changes the shape, the screen fails with an error instead of showing wrong data |
| `components/` | Pieces used on more than one screen, such as the provenance, the scope sentence, the empty state and the figure |
| `lib/` | Formatting and utilities |

The tests sit next to each file (`*.test.tsx`), with Vitest, Testing Library and MSW.
`themes.contract.test.ts` runs against a real API and checks that the contract matches on both
sides.

### API5-Pipeline

Python 3.12, `psycopg2`, `requests`, and `sentence-transformers` with `scikit-learn` for the
embeddings, which run locally on the CPU. The code is in
[`pipeline/`](https://github.com/Concord-API/API5-Pipeline/tree/main/pipeline), as flat modules
grouped by prefix:

| Modules | What they do |
| --- | --- |
| `harvest*.py`, `datajud.py`, `esaj_tjsp.py`, `stj_*.py`, `doaj.py`, `scielo.py`, `oai.py` | Collection. Each source has its own command; `python -m pipeline` collects DataJud and runs the rest |
| `transform.py`, `staging*.py`, `raw_schema.py` | Flattening from `raw` to `staging` |
| `dw_*.py` | Building the dimensions, the fact and the bridges of the `dw` |
| `theme_*.py`, `*_link.py`, `strength_config.py`, `search_synonym.py` | Themes, embedding links, score settings and search synonyms |
| `integrity.py` | The checks that block an inconsistent load |
| `load_file.py`, `publish.py`, `sample.py` | Exporting the load file, publishing the release and the sample load |
| `run.py`, `__main__.py` | The run order |

The configuration data, such as the TPU, the theme groups, the synonyms and the scholarship sources,
is in `pipeline/data/`. `tests/fixtures/dw_schema.sql` is a copy of the `dw` schema for the tests,
and the CI warns when it drifts from the API migrations.

### Where to change what

| I want to... | Where to change | Read first |
| --- | --- | --- |
| Change a text or a block on a screen | Frontend, `src/features/<screen>` | — |
| Create a page | Frontend, `src/routes` and `src/features`, and `src/api` if it calls the API | — |
| Show data that is already in the `dw` | Backend: contract in `Ratio.Application/Abstractions`, reader in `Ratio.Infrastructure/Persistence`, registration in `DependencyInjection.cs` and controller in `Ratio.Api/Controllers`. Frontend: `src/api` with the `zod` schema | [Tests](../DevOps/tests/README.md) |
| Change a display rule that does not depend on the database, such as the missing-data message or the citation | Backend, `Ratio.Application` | — |
| Change a computation: percentage, score or aggregation | Backend: a new migration, never edit an old one. Pipeline: update the schema copy and build a load at the new version | [Database](../DevOps/database/README.md), [ETL](../Data/etl-documentation.md) |
| Bring new data from a source | Pipeline: collector and `dw` build. Backend: migration for the new table | [ETL](../Data/etl-documentation.md), [Database](../DevOps/database/README.md) |
| Change the installation on the server | Backend, `deploy/` | [Deploy](../DevOps/deploy/README.md) |
| Change what is monitored | Backend, `observability/` and `Ratio.Api/Observability` | [Monitoring](../DevOps/monitoring/README.md) |
| Change the CI | `.github/workflows/` in the repository | [CI](../DevOps/ci/README.md) |

## 5. Architecture decisions

Each decision follows the ADR format: the context, the decision and the consequences. The details
are in the doc named in each one.

### 1. Ratio runs on the client's server, on Windows

- **Context:** the client runs Windows Server and the data stays on its network. The team has no
  access to that server: it only writes to a shared folder from a secondary machine.
- **Decision:** a local (on-premise) installation. IIS serves the website and acts as the reverse
  proxy, the API runs as a Windows service, published for `win-x64`, and the installation is done by
  PowerShell scripts that the client's IT runs.
- **Consequences:** nothing depends on the cloud to work. Every version is delivered as a file and
  installed by people, so the scripts check, rehearse and roll back on their own. The CI tests the
  installation on Windows with IIS before `main`.
- **Details:** [Deploy](../DevOps/deploy/README.md), [CI](../DevOps/ci/README.md).

### 2. The data is prepared on our side and arrives as a load file

- **Context:** the collection needs internet access, the DataJud key, Python and hours of running,
  and some sources block automated access. The client's server only needs to answer requests.
- **Decision:** the Pipeline runs on the team's side, on its own load database, and delivers a SQL
  file that replaces the whole `dw` in a single transaction.
- **Consequences:** the client's server has no Python and no access to the sources. Updating the
  data means applying a new load, and there is no partial update. A load that fails halfway does not
  leave the database half done.
- **Details:** [ETL](../Data/etl-documentation.md#4-data-load-load).

### 3. The API owns the database structure

- **Context:** the Backend and the Pipeline use the same `dw`. If both created tables, the structure
  could drift without anyone noticing.
- **Decision:** only the API migrations create and change the `dw`. The API applies them on startup,
  with DbUp, and records each one in `migrations.schema_versions`.
- **Consequences:** the Pipeline refuses to run if the `dw` does not exist. The load carries a guard
  that refuses it on a database at another version. Every structure change goes through a new
  migration, and the Pipeline has to build a load at the new version.
- **Details:** [Database](../DevOps/database/README.md).

### 4. The heavy computation is ready in the database

- **Context:** the numbers only change when a new load comes in, and the search has to answer fast.
- **Decision:** the aggregates (score, court, panel, year, instance, provenance) are materialized
  views, refreshed at the end of each load. The search is a SQL function over Portuguese text,
  without accents and with synonyms. The API reads the ready-made results and caches them until the
  next load.
- **Consequences:** the API is thin and requests are fast. On the other hand, changing a
  computation takes a new migration and a new load, and the rule lives in SQL, not in C#.
- **Details:** [ETL](../Data/etl-documentation.md#destination-model), [Database](../DevOps/database/README.md).

### 5. PostgreSQL 16 database

- **Context:** the product is a search over legal text in Portuguese with precomputed numbers.
- **Decision:** PostgreSQL 16, with the ICU `pt-BR` collation and the `unaccent` and `pg_trgm`
  extensions.
- **Consequences:** the search uses the database's own Portuguese full-text search and trigram
  similarity, with no separate search engine. The client has to provide PostgreSQL 16 with these
  extensions created by a superuser, because no migration creates them.
- **Details:** [Database](../DevOps/database/README.md).

### 6. The API only reads and sits behind IIS

- **Context:** the user only queries, and the API does not need to be reachable from outside the
  server.
- **Decision:** every route is a `GET` and the API listens on `127.0.0.1` only. The website reaches
  it through the IIS proxy, at the same address, so there is no CORS in production.
- **Consequences:** there is no login and no user data stored. A feature that writes data requires
  revisiting this decision, the security and the database.
- **Details:** [Deploy](../DevOps/deploy/README.md).

### 7. Switching versions without taking the system down

- **Context:** an update cannot leave the user without an answer, and a bad version has to roll back
  quickly.
- **Decision:** two API services, `RatioApi-A` and `RatioApi-B`. The new version starts in the free
  slot, is checked through `/health` and `/health/ready`, and only then does IIS point to it
  (blue-green).
- **Consequences:** rolling back a version means pointing back to the previous slot. The server
  keeps two installed versions at the same time.
- **Details:** [Deploy](../DevOps/deploy/README.md).

### 8. Monitoring with OpenTelemetry and a local stack

- **Context:** the team has no access to the server, so the client's IT has to see on its own
  whether the system is healthy.
- **Decision:** the API emits metrics, logs and traces in the OpenTelemetry standard. Alloy receives
  them and collects the rest, and Prometheus, Loki, Tempo and Grafana run on the server itself.
- **Consequences:** no monitoring data leaves the client. The stack is installed and updated by its
  own scripts, after the first deploy.
- **Details:** [Monitoring](../DevOps/monitoring/README.md).

### 9. No number comes from generative AI

- **Context:** the product rule is that every number is traceable to its source.
- **Decision:** no language model is called during the load or during a request. The sentences of
  each theme are built from templates, with numbers from the `dw`. The embeddings, generated locally
  by the Pipeline, are used only to link scholarship, precedents and rulings to the themes, and each
  link stores the similarity and the method.
- **Consequences:** every sentence and every number can be checked in the database. The theme text
  is simpler than a generated text.
- **Details:** [ETL](../Data/etl-documentation.md#36-settings-synonyms-and-narratives).

## 6. How the code reaches the client

In summary:

1. Each task has a branch, which goes by PR into the user story branch (`usX`) or into `us0`. The
   user story goes into `main` by PR, with the CI checks and the review.
2. On the merge into `main`, the `Backend Release` and `Frontend Release` workflows publish the
   zips with their hash. The Pipeline publishes the load as a `load-...` release.
3. On the secondary machine, the team writes the files to the server's `ratio-entrada` folder.
4. On the server, the client's IT runs the installer, applies the load and follows the monitoring.

The whole process, from the client's need to the server, is in the [DevOps doc](../DevOps/README.md),
with one doc per front. The branch, commit and release rules are in
[How to contribute](../../README.md#how-to-contribute).

## 7. Where to start

### Reading order

1. This doc.
2. The [README](../../README.md): the problem, the features and the backlog.
3. The [acceptance criteria](../Scrum/acceptance-criteria.md) and the
   [functional](../Requirements/functional-requirements.md) and
   [non-functional requirements](../Requirements/non-functional-requirements.md).
4. The [ETL doc](../Data/etl-documentation.md) and the [dimensional model](../Data/dimensional-model.svg):
   where each number comes from.
5. The [DevOps doc](../DevOps/README.md), starting with the [CI](../DevOps/ci/README.md) and the
   [Tests](../DevOps/tests/README.md): what runs on each PR.
6. How the team works: [task model](../Scrum/task-model.md), [DoR](../Scrum/definition-of-ready.md)
   and [DoD](../Scrum/definition-of-done.md).

### Running it on your machine

**Before you start:**

- .NET SDK 10 (the exact version is in the Backend's `global.json`).
- Node.js 24 and npm 11 (the versions are in the Frontend's `package.json`).
- Python 3.12, for the Pipeline.
- Docker, for PostgreSQL 16. An installed PostgreSQL 16 also works.

**1. Database.** Create a PostgreSQL 16 with the ICU `pt-BR` collation and both extensions:

```bash
docker run -d --name ratio-pg -e POSTGRES_PASSWORD=<local password> -e POSTGRES_DB=ratio -e POSTGRES_INITDB_ARGS="--locale-provider=icu --icu-locale=pt-BR --encoding=UTF8 --locale=C.utf8" -p 5432:5432 postgres:16
```

```bash
docker exec ratio-pg psql -U postgres -d ratio -c "CREATE EXTENSION IF NOT EXISTS unaccent; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

**2. API.** In the `Ratio/` folder of API5-Backend, start the API pointing at that database:

```bash
ConnectionStrings__Ratio="Host=127.0.0.1;Port=5432;Database=ratio;Username=postgres;Password=<local password>" dotnet run --project Ratio.Api
```

On startup, the API applies the migrations and creates the `dw`. Check `http://127.0.0.1:5000/health`,
which answers `200`, and Swagger at `http://127.0.0.1:5000/swagger`. `/health/ready` still says there
is no load.

**3. Sample data.** With the `dw` already created by the API, apply the Backend's sample load, from
the root of API5-Backend:

```bash
docker exec -i ratio-pg psql -U postgres -d ratio -v ON_ERROR_STOP=1 < acceptance/sample-load.sql
```

Within 60 s, `/health/ready` starts answering that the load is ready and `/api/themes` returns the
sample themes.

**4. Website.** In the `ratio/` folder of API5-Frontend:

```bash
npm ci
```

```bash
echo "VITE_API_URL=http://127.0.0.1:5000" > apps/web/.env.local
```

```bash
npm run dev
```

Open `http://localhost:5173`. In development, the API accepts calls from that origin
(`appsettings.Development.json`).

**5. Pipeline, only if you are changing the load.** At the root of API5-Pipeline:

```bash
python3.12 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
```

```bash
cp .env.example .env
```

Fill `DATABASE_URL` with a load database that the API has already migrated (repeat steps 1 and 2
with another database). `python -m pipeline.sample` builds a load from the Pipeline's own sample
data, without reaching the sources. To collect for real, you need the `DATAJUD_API_KEY`; the
commands are in the [ETL doc](../Data/etl-documentation.md#7-scheduling-and-automation).

## 8. Domain glossary

The code uses English terms and the screens use Portuguese. The table gives both.

| Term | In the code | What it is |
| --- | --- | --- |
| Theme (*tema*) | `theme`, `dim_theme` | What the user searches for and Ratio shows: one or more TPU subjects grouped as a thesis. The `theme_key` does not change between loads. Not to be confused with a repetitive theme |
| Subject (*assunto*) | `subject`, `dim_subject` | The official classification of what the case is about, in the TPU |
| TPU | `tpu.json` | CNJ's Unified Procedural Tables (*Tabelas Processuais Unificadas*): the official lists of classes, subjects and movements |
| DataJud | `datajud.py` | CNJ's public database with the data and the movements of the cases. It is the source of the metrics |
| Case (*processo*) | `dim_case` | A case in court, identified by its number in the `NNNNNNN-DD.AAAA.J.TR.OOOO` format |
| Movement (*movimentação*) | `fact_case_event`, `dim_movement` | Each record of a case's progress. The outcome of a judgment only appears as a movement, and only the checked codes count in the metric |
| Claim upheld, claim dismissed (*procedência*, *improcedência*) | `Granted`, `Denied`, `pretensao_autor` | The outcome of the claim of whoever filed the suit |
| Appeal upheld, appeal dismissed (*provimento*, *não provimento*) | `Granted`, `Denied`, `pretensao_recorrente` | The outcome of an appeal, that is, of the claim of whoever appealed |
| Polarity (*polaridade*) | `polarity` | Whose claim was upheld: the plaintiff's or the appellant's. The two are never added into the same percentage |
| Judged (*julgado*) | `judged` | A case with an outcome that counts in the metric |
| Level, instance (*grau*, *instância*) | `level`: `first`, `second`, `superior` | First level (a judge), second level (the state court of justice) and superior court (STJ and STF) |
| Judging body (*órgão julgador*) | `judging_body`, `dim_judging_body` | Who decided: a trial court, a panel of the state court (*câmara*), a panel or section of the STJ (*turma*, *seção*) |
| Divergent panel (*câmara divergente*) | `PanelDivergence` | A panel whose percentage is 20 points or more away from its own court, with at least 5 judged cases |
| Strength of the understanding (*força do entendimento*) | `strength`, `theme_strength` | The 0-to-100 score that says how settled the understanding is. It comes with the grade Consolidada, Dominante, Em formação or Divergente, and is only graded from 10 judged cases on |
| Qualified precedent (*precedente qualificado*) | `precedent`, `dim_precedent` | A decision that binds the courts: súmula, repetitive theme, IRDR, IAC or repercussão geral. Today the database has the STJ repetitive themes |
| Repetitive theme (*tema repetitivo*) | `stj_precedents.py` | An STJ precedent judged as a repetitive appeal, with a thesis the other courts follow |
| Ruling, headnote (*acórdão*, *ementa*) | `ruling`, `dim_ruling` | A decision by a panel and its published summary |
| Legal scholarship (*doutrina*) | `doctrine`, `dim_doctrine` | Academic law articles, linked to the themes so the user knows what to cite |
| Sample (*amostra*) | `theme_case_sample` | The cases shown as the auditable basis of a theme |
| Provenance (*proveniência*) | `provenance`, `data_provenance` | The source and extraction date of every number |
| Scope (*escopo*) | `scope` | The courts the database covers, stated on every screen with numbers |
| Load (*carga*) | `load_file.py`, `ratio-load.sql` | The file that replaces the whole `dw` in the client's database |
| Schema version (*versão do schema*) | `V0NN`, `migrations.schema_versions` | The last migration applied. A load only goes into a database at that same version |
| Slot | `RatioApi-A`, `RatioApi-B` | Each of the two API installations used in the version switch |

## Bibliography

- BROWN, Simon. **The C4 model for visualising software architecture**. Available at:
  <https://c4model.com/>.
- NYGARD, Michael. **Documenting Architecture Decisions**. Cognitect, Nov. 15, 2011. Available at:
  <https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions>.
