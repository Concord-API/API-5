# Ratio Manual

See the portuguese(br) version [here](../pt_br/Manual/README.md).

| | |
| --- | --- |
| Written by | Vinicius - PO |
| Updated on | Dec 10, 2026 |
| PDF version | [manual-do-ratio.pdf](../pt_br/Manual/manual-do-ratio.pdf) (Portuguese) |

## 1. Introduction

This manual describes Ratio as a whole: what the system does, the parts it is made of, how the data reaches the screen, how to install versions and data loads, how to monitor it, how to protect it and how to evolve the code. It matches the December 2026 version, checked against the `main` branch of the API-5, API5-Backend, API5-Frontend and API5-Pipeline repositories.

The system's screens, messages and scripts are in Portuguese. This manual keeps them exactly as they appear, so they can be searched for in logs and on screen.

### How the manual is organised

| Section | Content |
| --- | --- |
| 2. Overview | What Ratio does, the product rules and what it does not do |
| 3. Architecture | The parts of the system, where each one runs and the design decisions |
| 4. Repositories | Where the code lives, how changes get in and how versions are numbered |
| 5 to 7. Pipeline, Backend and Frontend | How each part works inside |
| 8. Deployment | Server requirements, installation, switching and rolling back versions, data loads and monitoring |
| 9. Security | Existing controls, credentials and court case data |
| 10. Operation | Health signals, dashboards, logs, backup and capacity |
| 11. Maintenance | Local environment, CI, evolution rules and open work |
| 12. Troubleshooting | Symptom, cause and what to do |
| 13. Glossary | Domain terms and reference documentation |

### Operation activities

| Activity | Where it happens | How |
| --- | --- | --- |
| Install and switch versions | Production server | PowerShell scripts that check, rehearse and undo on their own |
| Apply the data load | Production database | One SQL file applied with `psql`, in a single transaction |
| Follow the system's health | Production server | Local Grafana; no monitoring data leaves the server |
| Collect data and build loads | Outside the production server | Python Pipeline, with internet access and the DataJud key |
| Develop and publish versions | GitHub, Concord-API organisation | Pull requests, CI and releases |

### Conventions in this manual

- File, command, service, variable and endpoint names appear in `code font`, exactly as in the code.
- No password, token or key appears here: only its name and where it is configured.
- The full technical documentation lives in the API-5 repository, in `Documentation` (and in `Documentation/pt_br` in Portuguese). This manual is the entry point and points to it when the detail is long.

## 2. Ratio overview

Ratio answers a question lawyers and judges ask: how are the courts deciding on this subject? The person describes the case in their own words and gets the related legal themes, ordered by the strength of the court's position, with the source of every number. The name comes from *ratio decidendi*, the reasoning that repeats and becomes a pattern in the decisions.

### Product rules

Three rules run through the whole system. Any future change must keep them, because users quote what they read in Ratio.

1. **Every number is traceable.** Each number shows its source, the extraction date and the `n` of cases it came from. No number is produced by generative AI.
2. **What does not exist is explained.** When data is missing, the screen says what is missing and why, instead of showing an empty field or a plausible value.
3. **Civil matters only, from five courts:** TJSP, TJRJ, TJMG, STJ and STF. Criminal cases are kept out of the base, because there a "procedência" (ruling for the plaintiff) is a conviction and the favourable percentage would be inverted.

### What the user does

| Feature | What appears on screen |
| --- | --- |
| Natural language search | Curated legal themes, not a list of cases, ordered by the strength score |
| Filters | Court, period, instance and minimum strength, with the case count per court |
| Strength score | A 0 to 100 score with the grade Consolidada, Dominante, Em formação or Divergente (consolidated, dominant, forming, divergent), graded from 10 judged cases |
| Position in prose | A sentence that opens with the number that answers the question, always with the `n` next to the percentage |
| Distribution of outcomes | A figure with granted, partially granted and dismissed, with the source |
| Yearly and per-court evolution | Year-by-year alignment with a trend sentence, per court and per chamber, flagging divergent chambers |
| Auditable base | A sample of cases, rulings with their headnotes, qualified precedents (STJ repetitive themes) and related legal scholarship |
| Case details | The details of each case in the sample, shown inside Ratio |
| Changed themes | Themes whose grant rate changed between 2021–2024 and 2025–2026, and the before and after of the STJ repetitive theme. Still in development: not in the current version of `main` |
| Export and citation | CSV of the theme's decisions and a ready-made citation, with source, date, scope and `n` |

### What Ratio does not do

- It has no login, no sign-up and no screen that saves data. Every API route is read-only (`GET`).
- It does not query the internet while serving the user. The data arrives through a load file, applied to the production database.
- It does not update data on its own. The base stays at the date of the last load applied, and that date appears on every screen with numbers.
- It does not cover criminal matters or courts outside the five listed.

## 3. Architecture

Ratio has two halves that do not connect directly. Outside the production server, the Pipeline collects and prepares the data and publishes a load file. On the production server, IIS, the API and PostgreSQL only answer queries. What links the two halves are files: the API and site releases and the data load, copied to the server's `ratio-entrada` folder.

```mermaid
flowchart TD
    subgraph EQUIPE["Data preparation and publishing · outside the production server"]
        direction LR
        F["Public sources<br/>DataJud, STJ, TJSP e-SAJ<br/>DOAJ, SciELO, OAI-PMH"] --> P["Pipeline · Python 3.12<br/>collects, builds the dw and<br/>generates the load file"]
        P --> GH["GitHub Releases<br/>API and site zips<br/>and the load-YYYYMMDD-V0NN"]
    end

    U(["User on the intranet"])

    subgraph SERVIDOR["Production server · Windows Server · intranet"]
        direction LR
        IIS["IIS · port 80<br/>React site (static)<br/>forwards /api and /health<br/>Grafana at /monitoramento/"] --> API["API .NET 10<br/>RatioApi-A :5001<br/>RatioApi-B :5002<br/>127.0.0.1 only, read-only"]
        API --> DB[("PostgreSQL 16<br/>dw: fact, dimensions, views<br/>migrations.schema_versions<br/>receives the load via psql")]
        API -->|"telemetry"| MON["Monitoring<br/>Alloy → Prometheus, Loki, Tempo → Grafana<br/>nothing leaves the server"]
    end

    GH -->|"files copied to ratio-entrada:<br/>installing versions and the load"| SERVIDOR
    U --> IIS
```

*Ratio architecture: the team's side and the client's server.*

The browser only talks to IIS; the API and the monitoring listen only on `127.0.0.1`, and nothing on the server needs internet access to work.

### Components

| Component | Where it runs | What it does |
| --- | --- | --- |
| Site | IIS on the production server | React pages, static files only; calls the API at `/api` on the same address |
| IIS | Production server, port 80 | Serves the site, forwards `/api/*` and `/health*` to the API (URL Rewrite and ARR) and publishes Grafana at `/monitoramento/` |
| API | Production server, two Windows services | Answers queries by reading the `dw` and applies the migrations on startup. Two slots (`RatioApi-A` and `RatioApi-B`) allow switching versions without stopping |
| Database | Production PostgreSQL 16 | Holds the `dw` (dimensional model) and the migration journal |
| Monitoring | Production server | Alloy collects; Prometheus (metrics), Loki (logs) and Tempo (traces) store; Grafana displays |
| Pipeline | The machine of whoever builds the load | Collects, transforms, validates and exports the load file |
| Load database | A working PostgreSQL 16, outside production | The Pipeline's working database (`raw`, `staging`, `etl`, `dw`); only the `dw` goes on to production |
| GitHub | Cloud | Code, CI (GitHub Actions) and releases |

### The path of a query

1. The user searches, for example, "plano de saúde negou cirurgia" (health plan refused surgery). The site calls `GET /api/themes?q=...`.
2. IIS forwards the call to the active API slot, on `127.0.0.1`.
3. The API calls the `dw.search_themes` function in the database, which searches in Portuguese, ignoring accents and using synonyms, and orders by the strength of the position.
4. The API adds the declared scope and returns JSON.
5. The site checks the format against a `zod` schema and draws the list.

### Architecture decisions

| Decision | Consequence for operation |
| --- | --- |
| Local install on Windows Server, no cloud | Every version arrives as a file and is installed by scripts run on the server |
| Data prepared outside the server and delivered as a load file | The server has neither Python nor access to the sources. Updating data means applying a full load; there is no partial update |
| The API owns the database structure | Only the API's migrations change the `dw`. The load refuses a database on another schema version |
| Calculations ready in the database (materialised views) | Fast queries; changing a calculation needs a new migration and a new load |
| PostgreSQL 16 with `unaccent`, `pg_trgm` and ICU `pt-BR` | The production database needs these extensions, created by a superuser |
| Read-only API, behind IIS | No login and no user data. Saving data in the future means reviewing security and the database |
| Blue-green version switch | Rolling back a version means pointing at the previous slot again |
| Local monitoring with OpenTelemetry | No monitoring data leaves the server |
| No number comes from generative AI | Every sentence and every number can be checked in the database |

## 4. Repositories and code organisation

Ratio lives in four repositories of the [Concord-API](https://github.com/Concord-API) organisation on GitHub. Each one has its own version numbering, its own CI and its own releases.

| Repository | Content | Technology | What it publishes |
| --- | --- | --- | --- |
| [API-5](https://github.com/Concord-API/API-5) | Official documentation (requirements, architecture, ETL, DevOps), in English and in `Documentation/pt_br`. Includes the other three as submodules and the QA Radar | Markdown | Nothing |
| [API5-Backend](https://github.com/Concord-API/API5-Backend) | The API, the database migrations, the install scripts (`deploy/`), the monitoring stack (`observability/`) and the sample load with the load test (`acceptance/`) | .NET 10, C#, Dapper, DbUp | `ratio-api-<tag>-win-x64.zip` and its hash |
| [API5-Frontend](https://github.com/Concord-API/API5-Frontend) | The site, in `ratio/` (monorepo with `apps/web` and `packages/ui`) | React 19, TypeScript, Vite | `ratio-web-<tag>.zip` and its hash |
| [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) | Collection, transformation and export of the load file | Python 3.12 | `ratio-load-YYYYMMDD-V0NN.zip`, with the SQL, the hash and the manifest |

### Branches and how changes get in

- `main` is the stable, protected branch. Nobody pushes directly to it or to the `usX` branches.
- Each feature has a `usX` base branch (for example `us21`).
- Each piece of work has a `<id>-<Title-With-Hyphens>` branch, created from the `usX` and merged into it by pull request.
- The `usX` goes into `main` by pull request, with green CI and approval from the `code-reviewers` team.
- Commits are in English, subject line only, with the types `feat`, `fix`, `refactor`, `docs`, `test` and `chore`.

### Release versioning

Every pull request to `main` in the Backend and the Frontend carries exactly one `release:*` label, which decides the `vX.Y.Z` version published when the `main` CI passes.

| Label | When to use it | Effect |
| --- | --- | --- |
| `release:sprint` | Last pull request of a delivery cycle | Bumps X and resets Y and Z (`v1.2.1` → `v2.0.0`) |
| `release:us` | Feature finished | Bumps Y and resets Z (`v1.2.1` → `v1.3.0`) |
| `release:fix` | Fix straight on `main` | Bumps Z (`v1.2.1` → `v1.2.2`) |
| `release:none` | Change with no effect on the installed application (CI, documentation) | Publishes no release |

The Backend and Frontend versions are independent: API `v1.2.0` does not match site `v1.2.0`. The load follows another rule: its name carries the extraction date and the database schema version (`load-YYYYMMDD-V0NN`).

### Access needed to maintain Ratio

| Access | What for |
| --- | --- |
| Read access to the four repositories | Download releases and read the documentation |
| Write access and the `code-reviewers` team | Evolve the code and approve pull requests to `main` |
| Organisation administration | Branch protection rules, CI secrets and teams |
| SonarQube Cloud account | Mandatory quality gate on the way to `main` |
| DataJud (CNJ) public key | Run the collection and build new loads |

## 5. Data pipeline

The Pipeline collects from the public sources, builds the `dw` dimensional model in its own load database and exports a SQL file that replaces the whole `dw` in the production database. It never runs on the production server: it needs internet access, the DataJud key and hours of runtime. Updating is manual and on demand, by design decision (D-17): there is no scheduler and no missed-run alarm.

### Sources

| Source | What it brings | Authentication |
| --- | --- | --- |
| DataJud (CNJ) | Civil cases from TJSP, TJRJ, TJMG and STJ, with their movements. It is the only source that counts in the metrics | Public key in `DATAJUD_API_KEY` |
| STJ open data | Repetitive themes (qualified precedents) and ruling summaries from the six civil bodies | None |
| TJSP e-SAJ | Public details of the TJSP cases that are in a theme's sample | None |
| DOAJ, SciELO and 47 OAI-PMH repositories | Legal scholarship articles | None |

Known source limitations: STF is in the product's scope but has no collector yet, because it is not in DataJud. Only STJ repetitive themes come in as qualified precedents. TJRJ, TJMG and STJ block automated access to their case lookups, so only TJSP has case details coming from the court's website.

### What happens in a run

1. **Collection.** The raw content goes to the `raw` schema of the load database. Collecting again never duplicates (upsert).
2. **Flattening.** Each movement becomes a row in `staging.case_event`. Cases with no number, a criminal subject or a class that is not allowed are dropped.
3. **Dimensional model.** Dimensions, fact (grain: one movement of one case) and bridges in the `dw`.
4. **Themes and links.** TPU subjects are grouped into themes with a stable key (`etl.theme_registry`). Scholarship, precedents and rulings are linked to the themes by local embeddings, each link with its similarity and method.
5. **Settings and sentences.** Score parameters, search synonyms and each theme's sentences, built from templates with numbers from the `dw`.
6. **Integrity.** Nine checks; any violation aborts without producing a file.
7. **Export.** `ratio-load.sql` and `ratio-load.manifest.json`.
8. **Publishing.** `python -m pipeline.publish` creates the `load-YYYYMMDD-V0NN` release in API5-Pipeline.

### How a judgment's outcome is read

DataJud has no outcome field. The outcome comes from the movements, and only six codes checked against the official TPU table count in the metric: 219, 220 and 221 (the plaintiff's claim) and 237, 238 and 239 (the appellant's claim). The two polarities are never added together. Every other code is neutral: when in doubt, it stays out.

### Integrity checks

| Check | What it prevents |
| --- | --- |
| fact without date | A fact with no date |
| penal subject | A criminal subject in the base |
| theme without subject | A theme with no linked subject |
| theme key outside the registry | A theme outside the stable key registry |
| decision movement not verified | An unchecked movement counting in the metric |
| theme summary diverging from the facts | A theme summary that differs from a direct recount of the fact table |
| provenance diverging from the facts | Provenance that differs from the fact and scholarship rows |
| judged theme without text | A judged theme with no sentence |
| doctrine link without score or method | A link with no similarity, method or model, or below the threshold |

### How to build a new load

Prerequisites: Python 3.12, PostgreSQL 16 for the load database, the API in the same version as production and the `.env` with `DATABASE_URL`, `DATAJUD_API_KEY` and, optionally, `LOAD_FILE_PATH`.

1. Start the API against the load database, so it creates the `dw` in the right version.
2. Optionally, collect scholarship: `python -m pipeline.harvest_doaj`, `harvest_scielo` and `harvest_oai`.
3. Collect the precedents: `python -m pipeline.harvest_precedents`.
4. Collect the rulings: `python -m pipeline.harvest_rulings`.
5. Run `python -m pipeline` (with `--top-up` to reinforce themes with fewer than 5 judged cases).
6. Collect the TJSP details: `python -m pipeline.harvest_court_sites`. With a large sample it takes hours, because of the 2 s wait between calls.
7. Run `python -m pipeline.propose` and register the new subject groups in `pipeline/data/theme_merge_groups.json`, after human review.
8. Run `python -m pipeline --skip-harvest` to bring steps 6 and 7 into the `dw`. Without it, the case details stay empty, with no error.
9. Run `python -m pipeline.publish`. It requires the manifest, a clean git tree and a new tag.

Missing variable, missing `dw` or integrity errors go to stderr and end with status 1. Full details in `Documentation/Data/etl-documentation.md` in API-5.

### The load manifest

`ratio-load.manifest.json` holds the schema version, the extraction date, the row count of each `dw` table, the cases decided in more than one court and the STJ decisions with no mapped panel. These counts are used to check the applied load (section 10).

## 6. Backend (API)

The API is a .NET 10 application that only reads the `dw` schema and returns JSON to the site. It runs as a Windows service, listens only on `127.0.0.1` and is reached through the IIS proxy. On startup it applies the database migrations; if a migration fails, the API does not start.

### Layers

| Project | Responsibility |
| --- | --- |
| `Ratio.Api` | HTTP entry: controllers, validation, errors in Portuguese in the ProblemDetails format, CORS for `GET` only, hosting as a Windows service, migrations on startup and telemetry |
| `Ratio.Application` | Read contracts (`I*Reader`) and rules that do not depend on the database: unavailable data, chamber divergence, citation, declared scope and CSV |
| `Ratio.Infrastructure` | SQL readers with Dapper and Npgsql, cache and the migrations (DbUp, `VNNN__*.sql` scripts) |
| `Ratio.Domain` | Exists in the solution, but is empty |

A large part of the logic lives in the database, not in C#: the search (`dw.search_themes`, `dw.top_themes`), the strength score and the aggregates per court, chamber, year and instance are functions and materialised views created by the migrations. So changing a calculation needs a new migration and a new load.

### Endpoints

Every route is `GET`.

| Route | What it returns |
| --- | --- |
| `/api/themes?q=...` | Themes that answer the search, ordered by strength, with filters |
| `/api/themes/{key}` | The theme: score, grade, sentence, distribution, evolution and courts |
| `/api/themes/{key}/panels` | Alignment per chamber and divergent chambers |
| `/api/themes/{key}/cases` | Auditable sample of cases |
| `/api/themes/{key}/precedents` | Qualified precedents linked to the theme |
| `/api/themes/{key}/rulings` | Rulings linked to the theme |
| `/api/themes/{key}/export` | CSV of the theme's decisions |
| `/api/cases/{number}` | A case's details |
| `/health` | Liveness: the API is up |
| `/health/ready` | Readiness: the `dw` has a published load (`Pronto`), is empty (503, `sem carga publicada`) or the database is unreachable |

Swagger is at `/swagger` in the development environment.

### Database

| Item | Detail |
| --- | --- |
| Engine | PostgreSQL 16, with the ICU `pt-BR` collation and the `unaccent` and `pg_trgm` extensions created by a superuser (no migration creates them) |
| `dw` schema | Dimensional model: 1 fact (`fact_case_event`), dimensions, bridges, support tables and materialised views. On `main`: 24 tables and 11 materialised views |
| `migrations` schema | The `schema_versions` table, DbUp's journal. The load's version lock reads from here |
| Migrations | `V001` to `V030` on `main` (31 scripts: there are two `V006`, accepted on purpose). They only add: there is no down migration |
| Concurrency | The migrator uses an advisory lock: if both slots start together, the second waits |
| Connection | `ConnectionStrings:Ratio`, written by the installer to the Windows registry. Pool of up to 40 connections |

### Cache

The API caches what only changes with a new load. Every 60 s it checks the date of the published load and drops the cache when it changes. After applying a load, wait up to 1 minute to see the new numbers.

## 7. Frontend (site)

The site is a set of static files in React 19 and TypeScript, served by IIS. It calls the API on the same address it was opened from (`/api`), so it needs no CORS in production. There are no access profiles: every intranet user sees the same screens, with no login.

### Technology

| Item | Choice |
| --- | --- |
| Build | Vite, in a monorepo with npm workspaces and Turborepo (`ratio/apps/web` and `ratio/packages/ui`) |
| Routes | TanStack Router; the `routeTree.gen.ts` tree is generated and never edited by hand |
| API calls | TanStack Query |
| Contract | Every API response is checked against a `zod` schema. If the API changes the format, the screen shows an error instead of wrong data |
| Look | Tailwind and shadcn/ui components (`@workspace/ui`) |
| Tests | Vitest, Testing Library and MSW, next to each file; a contract test against a real API (`themes.contract.test.ts`) |
| Versions | Node.js 24 and npm 11.12.1, pinned in `package.json` |

### Screens

| Address | Screen |
| --- | --- |
| `/` | Home and search |
| `/busca` | Theme list, with filters |
| `/tema/$key` | Theme page, with the `resumo` (summary) and `base` tabs |
| `/processo/$numero` | A case's details |
| `/limitacoes` | The base's declared limitations |

### Configuration

The only variable is `VITE_API_URL`, read at build time. In production it is empty, so the site calls the API on its own address. In development it points to `http://127.0.0.1:5000`, in `apps/web/.env.local`.

### Where to change things

| Change | Folder |
| --- | --- |
| Text or block on a screen | `src/features/<screen>` |
| New page | `src/routes` and `src/features` |
| New data from the API | `src/api`, with the response's `zod` schema |
| Piece used on several screens (provenance, scope, empty state, figure) | `src/components` |

## 8. Infrastructure, environments and deployment

Ratio runs entirely on an intranet Windows Server and is installed by PowerShell scripts kept in `deploy/` in API5-Backend. The scripts check the prerequisites, switch versions without taking the system down (blue-green) and undo what they did on their own when something fails. This section summarises the process; the full step-by-step, with the decisions and failure recovery, is in the Deploy documentation (`Documentation/DevOps/deploy/README.md` in API-5).

### Environments

| Environment | What for |
| --- | --- |
| Development | The developer's machine, with PostgreSQL in a container (section 11) |
| CI (GitHub Actions) | Tests, quality analysis and a full install on Windows with IIS before each `main` |
| Homologation | Windows VM (4 vCPU, 8 GB) used to rehearse installation, load testing and monitoring |
| Production | Windows Server on the intranet |

### Server requirements

| Item | Requirement |
| --- | --- |
| System | Windows Server 2019 or newer (build 17763+). Windows Server 2022 needs the cumulative updates (it worked on build 20348.5622) |
| Disk | At least 5 GB free on `C:` |
| Permission | Local administrator, in an interactive RDP session |
| PowerShell | Windows PowerShell 5.1, with `curl.exe` |
| IIS | The installer enables the features and installs URL Rewrite and ARR from the `pre-requisitos` folder |
| Microsoft Edge | 111 or newer; the installer installs it from `pre-requisitos` if it is missing |
| .NET | Not needed: the API is published *self-contained* for `win-x64` |
| PostgreSQL | 16, on the same server or another one on the same network, with the ICU `pt-BR` collation and the `unaccent` and `pg_trgm` extensions |
| Port 80 | Free for the `Ratio` site. The installer stops the "Default Web Site" and opens the HTTP firewall rule |

CPU, memory and disk capacity with the full base has not been measured yet (section 10).

### What stays installed

| Item | Value |
| --- | --- |
| Root folder | `C:\Ratio`, with the versions in `C:\Ratio\versoes` and the state in `C:\Ratio\estado.json` |
| Logs | `C:\ProgramData\Ratio\logs` (installation, rollback and API) |
| API services | `RatioApi-A` (port 5001) and `RatioApi-B` (port 5002), on `127.0.0.1` only, each with the virtual account `NT SERVICE\RatioApi-X` |
| IIS site | `Ratio`, port 80, pool `Ratio`. The rehearsal site `Ratio-previa` uses port 8090 during the switch |
| Database connection | Registry key `HKLM:\SOFTWARE\Ratio\ConexaoBanco`, readable only by Administrators and SYSTEM |
| Versions kept | The active one and the previous one. Older ones are deleted at each installation |

The site's `web.config` forwards `/api/*` and `/health*` to the active slot's port, returns `index.html` for the site's routes and sets the `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: same-origin` headers.

### Prepare the database (once, by the DBA)

The API's migrations create the whole `dw`, but not the database, the user or the extensions. The API user must own the database, because the API applies the migrations on startup. As a superuser, in `psql`:

```sql
CREATE ROLE ratio_api LOGIN PASSWORD '<strong password>';
CREATE DATABASE ratio OWNER ratio_api TEMPLATE template0 ENCODING 'UTF8' LOCALE_PROVIDER icu ICU_LOCALE 'pt-BR' LOCALE 'C';
\c ratio
CREATE EXTENSION IF NOT EXISTS unaccent;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

The collation parameters are the same as the database used in the CI acceptance test. The names `ratio` and `ratio_api` are the defaults the installer suggests; they can be different. The password cannot contain `;` or quotes.

### Get a version's files

Each version is published in the GitHub releases, with a `.sha256` next to each zip.

| File | Repository |
| --- | --- |
| `ratio-api-vX.Y.Z-win-x64.zip` and `.sha256` | API5-Backend |
| `ratio-web-vX.Y.Z.zip` and `.sha256` | API5-Frontend |
| `ratio-load-YYYYMMDD-V0NN.zip` and `.sha256` | API5-Pipeline |

On a machine with GitHub access, set up the source folder like this and send it with `enviar-ratio.bat <destination> [vX.Y.Z]`, which copies, checks each file's hash at the destination and logs everything to `%TEMP%\ratio-envio-*.log`:

```
instalador\        instalar-ratio.*, voltar-versao.*, ratio-comum.ps1, web.config
pre-requisitos\    rewrite_amd64_en-US.msi, requestRouter_amd64.msi, MicrosoftEdgeEnterpriseX64.msi
vX.Y.Z\            one ratio-api-*-win-x64.zip and one ratio-web-*.zip, each with its .sha256
```

The destination is the server's `ratio-entrada` folder, for example `\\<server>\ratio-entrada`.

### First installation

1. Prepare the database (above) and confirm the application server can reach PostgreSQL.
2. Send the files to `ratio-entrada`.
3. On the server, in an RDP session, run `instalar-ratio.bat` from `ratio-entrada`. It asks for administrator elevation.
4. Answer the database server, port, database, user and password, or pass `-BancoServidor`, `-BancoPorta`, `-BancoNome`, `-BancoUsuario` and `-BancoSenha`.
5. Follow the eight stages: server, Edge, version files (hash), database, IIS, starting the new slot, switch and final check.
6. At the end, slot A is active and the site answers at `http://<server>/`. The warning "o banco ainda nao tem a carga de dados" (the database has no data load yet) is expected until the first load.
7. Apply the first data load (below).

**How to check:** `http://<server>/health` answers `Saudável` (healthy), and `http://<server>/health/ready` answers 200 with `Pronto` (ready) after the load.

### Update to a new version

1. Back up the database (section 10), because the new version may bring migrations.
2. Send the new `vX.Y.Z` folder to `ratio-entrada`.
3. Run `instalar-ratio.bat`. The saved connection is reused; use `-ReconfigurarBanco` to change it.
4. The installer starts the version on the free slot, applies the migrations, checks `/health` (up to 90 s) and `/health/ready`, rehearses the site on port 8090, points IIS at the new version and, 10 s later, stops the old slot.
5. If the new version brings a new migration, apply the load built for that schema version.

If any stage fails, the installer undoes what it did, prints "A operacao NAO foi concluida" (the operation was NOT completed) with the log path and, in most cases, "A versao X continua no ar, sem nenhuma alteracao" (version X is still up, unchanged). Running a version that is already active again answers "Nada a fazer" (nothing to do); use `-Reinstalar` to force it.

### Roll back to the previous version

1. On the server, run `C:\Ratio\voltar-versao.bat` (`-Sim` skips the confirmation).
2. The script starts the previous slot, checks its health, rehearses the site, points IIS back and stops the current slot.
3. Running it again goes back to the other version. Only one previous version is kept.

Rolling back does not undo migrations: the database is shared by both slots. If the new version changed the schema in a way the previous one does not understand, restore the backup taken before the update.

### Apply a data load

No Deploy script applies the load: it is a manual procedure with `psql`. The file only works on a database at the same schema version it was built for.

1. Back up the database.
2. Check the zip's hash in PowerShell, comparing it with the `.sha256`:

   ```
   (Get-FileHash .\ratio-load-YYYYMMDD-V0NN.zip -Algorithm SHA256).Hash.ToLower()
   ```
3. Extract the zip. It holds `ratio-load.sql`, its hash and `ratio-load.manifest.json`.
4. Check the database's schema version; it must match the one in the load's name (`V0NN`):

   ```sql
   SELECT max(scriptname) FROM migrations.schema_versions;
   ```
5. Apply it:

   ```
   psql -h <database server> -U <API user> -d <database> -v ON_ERROR_STOP=1 -f ratio-load.sql
   ```
6. Wait up to 1 minute and check `/health/ready` (200, `Pronto`) and one count against the manifest, for example `SELECT count(*) FROM dw.fact_case_event;`.

The load is a single transaction: version lock, `TRUNCATE` of the whole `dw`, data, view refresh and `COMMIT`. If it fails at any point, the database keeps the previous data. The errors "O banco não foi migrado pela API" (the database was not migrated by the API) and "Versão de schema diferente" (different schema version) stop the load before deleting anything.

### Install the monitoring

The monitoring stack is in `observability/` in API5-Backend, outside the releases. It is installed after the first deploy.

1. On a machine with internet access, run `Get-ObservabilityArtifacts.ps1 -Destination <folder>`. It downloads Prometheus 3.15.0, Loki 3.7.8, Tempo 3.1.1, Alloy 1.20.1, Grafana 13.2.3 and WinSW 2.12.0 and checks each one's SHA256. Take the folder to the server.
2. On the server, in an RDP console (scripts that ask for a password hang over remote access), run `Install-Observability.ps1 -ArtifactsPath <folder>` as administrator. The first time, it asks for the Grafana `admin` password.
3. Run `Initialize-PostgresMonitoring.ps1 -PostgresBin <PostgreSQL bin folder> -PostgresService <PostgreSQL service>`. It enables `pg_stat_statements` (it may restart PostgreSQL), creates the `ratio_monitor` role, read-only for monitoring, and writes `RATIO_MONITOR_DSN` into the Alloy service.
4. In IIS: enable `Web-WebSockets`, turn on `preserveHostHeader` in ARR and create in `globalRules` the rule `^monitoramento(/.*)?$` to `http://127.0.0.1:3000/monitoramento{R:1}`, with `stopProcessing`.
5. Set `OpenTelemetry__Endpoint=http://127.0.0.1:4317` in the active API service's environment and restart the service.

**Warning:** the API installer rewrites the services' environment at every installation and every rollback, and deletes `OpenTelemetry__Endpoint`. Redo step 5 after every version switch, until the installer keeps this variable.

### Known deployment issues

- The monitoring stack was only installed on the homologation VM, never on a production server.
- The Alloy probes point to port 5000, but the API uses 5001 and 5002: the "API no ar" and "Dado pronto" panels turn red while the API is working, and the services panel does not show `RatioApi-A` and `RatioApi-B`. The fix is open.
- There is no uninstall script for the monitoring.
- Alloy may stay stopped after the server restarts (seen on the VM); run `Start-Service Alloy`.
- `/monitoramento/` was only tested from a single machine, never from another workstation on the network or over HTTPS.

## 9. Security, access and LGPD

Ratio has a small attack surface: it only reads public data, has no login, saves nothing from the user and does not need internet access to work. Security depends mainly on keeping the API and the monitoring bound to `127.0.0.1`, the site restricted to the intranet and the database credentials under tight control.

### Controls already in place

| Control | How it works |
| --- | --- |
| Local-only API | The services listen on `127.0.0.1:5001` and `:5002`. The installer fails if the API listens outside localhost |
| Read-only | Every route is `GET`; CORS for `GET` only and, in production, with no allowed origins |
| Minimal service accounts | Each slot runs with the virtual account `NT SERVICE\RatioApi-X`, with write access only to the logs folder and read access to its own folder |
| Secret outside the code | The database connection is in the registry key `HKLM:\SOFTWARE\Ratio\ConexaoBanco`, for Administrators and SYSTEM only, and reaches the service as `ConnectionStrings__Ratio`. Without it, the API does not start and names the variable |
| Package integrity | Every version and load zip has its SHA256 checked when sent and when installed |
| HTTP headers | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, no `X-Powered-By` |
| Local monitoring | Every port of the stack listens only on `127.0.0.1`. Grafana has no sign-up or anonymous access, requires a strong password (12+ characters) and runs in offline mode. No monitoring data leaves the server |
| Monitoring role | `ratio_monitor`: no superuser, cannot create databases or roles, up to 5 connections, member of `pg_monitor` |
| Privacy in the metrics | The no-result search metric does not record the search text, and the traces hide the query string |

### Ratio credentials

| Credential | Where it is kept | Who needs it |
| --- | --- | --- |
| PostgreSQL superuser | Password vault | DBA: create the database and extensions, restore backups, prepare the monitoring |
| API user (database owner) | Windows registry, written by the installer | Installation, backup and applying loads |
| Grafana `admin` | Set when installing the monitoring | Operation; changed with `Reset-GrafanaAdminPassword.ps1` |
| `RATIO_MONITOR_DSN` | Alloy service environment, generated by the script | Nobody needs to type it |
| DataJud key | The `.env` of whoever builds loads, never committed | Team that builds loads |
| GitHub and SonarQube Cloud access | Organisation accounts | Development team |

### Rules for the production database

| Allowed | Not allowed, outside an agreed procedure |
| --- | --- |
| Apply the official load for the same API version | Apply a load from another version or edited by hand |
| Take, keep and restore backups | Delete or edit `migrations.schema_versions` |
| Query the data through Ratio | Give the API user's password to another application |
| Ask for a fix or a new load | Change tables, views, functions or fix numbers directly in the database |

An urgent fix directly in the database is an exception: backup first, a reviewed script, a record of what was done and, if the structure changed, a later migration that reproduces the change.

### LGPD and court case data

- The data comes from official public sources (DataJud, STJ open data, the public e-SAJ lookup) and from open academic repositories. No data from Ratio's users is collected or stored.
- The cases and the names of judges and parties that appear are the ones the official source already exposes. Requirement NFR-21 asks that a case under judicial secrecy is never shown; the Pipeline has no filter of its own for the secrecy level and relies on the public source only publishing public cases. This point must be validated and the decision recorded.
- Backups hold Ratio's data: they are kept in a restricted-access location and never go to a repository or outside the internal network.
- The scholarship and ruling collections respect the sources' licences (STJ ruling summaries are Creative Commons Attribution). Courts that forbid robots or require a captcha are not collected.

### Security recommendations

1. Publish the site over HTTPS in IIS, with an intranet certificate. Today the installer creates the site on port 80 only.
2. Restrict access to the site and to `/monitoramento/` to the internal network in the firewall, as NFR-17 requires.
3. Keep the credentials in a vault and change the API user's and the Grafana `admin` passwords when someone with access leaves the project.
4. Keep Windows Server up to date with the cumulative updates.
5. Review this section before any feature that saves data or uses an external language model: NFR-18 requires it to be optional, audited and capped in cost.

## 10. Operation

Ratio is followed through Grafana at `http://<server>/monitoramento/` and the `/health` and `/health/ready` probes. There are no alerts configured: the panel colours are visual only and nothing sends a notification. That is why the check routine below is the main defence while there are no alerts.

### Health signals

| Signal | Healthy | Where to see it |
| --- | --- | --- |
| API up | `GET /health` answers 200 `Saudável` | Browser, "API no ar" panel |
| Data ready | `GET /health/ready` answers 200 `Pronto` with the extraction date | Browser, "Dado pronto" and "Estado do DW" panels |
| Services | The active slot (`RatioApi-A` or `RatioApi-B`) Running and Automatic; the other one stopped and Manual | `Get-Service RatioApi-*` |
| Database | `pg_up` = 1, cache hit above 99% | "Ratio · Banco" dashboard |
| Response time | P95 below 1 s (green); orange from 1 s, red from 3 s | "Ratio · Visão geral" dashboard |
| Errors | 5xx below 1% of requests | "Erros 5xx" panel |
| Server | CPU, memory and disk below 80% | "Ratio · Servidor" dashboard |
| Schema version | Same as the last script of the installed API | `SELECT max(scriptname) FROM migrations.schema_versions;` |

### Grafana dashboards

The six dashboards are in the "Ratio" folder, are reloaded from the files every 60 s and cannot be edited on screen.

| Dashboard | What it shows |
| --- | --- |
| Ratio · Visão geral (overview, home) | API up, data ready, `dw` state, age of the last load, requests per minute, P50/P95/P99 and 5xx errors |
| Ratio · API | Per route: requests, P95 and errors; .NET memory, GC and threads; slow and failed requests (Tempo); logs (Loki) |
| Ratio · Dados (data) | Timeline of the `dw` state, load age and searches with no result |
| Ratio · Banco (database) | Connections, size, cache hit, commits and rollbacks, locks and the 10 most expensive queries |
| Ratio · Servidor (server) | CPU, memory, disk, network, IIS and the state of Ratio's services |
| Ratio · Carga (load test) | k6 load test results; empty in production |

The "Idade da última carga" (age of the last load) measures the data's extraction date, not the date the load went into the database. Showing weeks right after a load is expected.

### Logs and retention

| What | Where | Retention |
| --- | --- | --- |
| API log | `C:\ProgramData\Ratio\logs\ratio-A-<date>.log` and `ratio-B-<date>.log` | 30 daily files |
| Installation and rollback | `C:\ProgramData\Ratio\logs\instalacao-*.log` and `voltar-versao-*.log` | No automatic cleanup |
| Metrics (Prometheus) | `C:\ProgramData\Ratio\observability\prometheus\data` | 30 days |
| Central logs (Loki) | `C:\ProgramData\Ratio\observability\loki\data` | 15 days |
| Traces (Tempo) | `C:\ProgramData\Ratio\observability\tempo\data` | 15 days |
| Stack services (WinSW) | `C:\Program Files\Ratio\observability\<component>\logs` | 8 files of 10 MB |

The API log follows the format `{Timestamp} [{Level}] {TraceId} {SpanId} {SourceContext} {Message}`, at Information level. The `TraceId` links the log line to the trace in Tempo.

### Backup and restore

Take a backup before installing a new version, before each load and on a periodic routine. The backup needs `pg_dump` from the same PostgreSQL version or newer.

1. Create it: `pg_dump -h <database server> -U <API user> -d <database> -Fc -f ratio-YYYYMMDD.dump`
2. Check it: `pg_restore -l ratio-YYYYMMDD.dump` must list `SCHEMA - dw` and `SCHEMA - migrations`.
3. Keep it in a restricted-access location.

To restore, stop `RatioApi-A` and `RatioApi-B` and run as **superuser** (the backup recreates the extensions; with the API user it fails with `must be owner of extension pg_trgm`):

```
pg_restore -h <database server> -U <superuser> -d <database> --clean --if-exists --exit-on-error ratio-YYYYMMDD.dump
```

Then check the schema version, start the active service and check `/health/ready`. The procedure was tested in a Linux container on Dec 4, 2026, but not yet on Windows Server: rehearse the restore on a test database before you need it.

Ratio needs no file backup beyond the database: the versions can be downloaded again from the releases. It is worth keeping `grafana.db` (`C:\Program Files\GrafanaLabs\grafana\data`), which holds the Grafana users.

### Recommended routine

The project has not set a formal schedule; this is the recommended routine.

| Frequency | Task |
| --- | --- |
| Daily | Open "Ratio · Visão geral": API up, data ready, P95 and 5xx errors |
| Weekly | Disk, CPU and memory in "Ratio · Servidor"; stack services and Alloy running |
| Monthly | Database backup restored on a test database; review of retention and of the space used by monitoring; Windows updates |
| At each load or version | Backup before; check the manifest, `/health/ready` and the schema version after |
| Every six months | Decide whether it is time for a new load: the base ages from the extraction date |

### Capacity and performance

The load test target is P95 below 500 ms with 100 concurrent users. On the CI runner it passes comfortably (P95 of 9.2 ms). On the homologation VM with 4 vCPU and 8 GB, the last measurement (Nov 26, 2026) had 0% failures and a P95 of 7.01 s, so the target is not met on that machine. No measurement was taken with the full base or on the production server, and no performance target was agreed with the PO. Measure on the real server before opening use to many people and size CPU, memory and disk from that (NFR-15).

Under database overload, the API answers 503 with `Retry-After: 5` and the message "O banco de dados está ocupado" (the database is busy), instead of hanging.

## 11. Maintenance and evolution

Every change goes in through a pull request, passes CI and only reaches the server as a release installed by the scripts. This section summarises what the team that evolves Ratio must follow; the detail is in `Documentation` in API-5 (Architecture, DevOps, Scrum).

### Run it on your own machine

Prerequisites: .NET SDK 10 (exact version in the Backend's `global.json`), Node.js 24 with npm 11, Python 3.12 and Docker.

1. Database:

   ```bash
   docker run -d --name ratio-pg -e POSTGRES_PASSWORD=<local password> -e POSTGRES_DB=ratio -e POSTGRES_INITDB_ARGS="--locale-provider=icu --icu-locale=pt-BR --encoding=UTF8 --locale=C.utf8" -p 5432:5432 postgres:16
   docker exec ratio-pg psql -U postgres -d ratio -c "CREATE EXTENSION IF NOT EXISTS unaccent; CREATE EXTENSION IF NOT EXISTS pg_trgm;"
   ```
2. API, in the `Ratio/` folder of API5-Backend. It creates the `dw` on startup; check `http://127.0.0.1:5000/health` and Swagger at `/swagger`:

   ```bash
   ConnectionStrings__Ratio="Host=127.0.0.1;Port=5432;Database=ratio;Username=postgres;Password=<local password>" dotnet run --project Ratio.Api
   ```
3. Sample data, from the root of API5-Backend:

   ```bash
   docker exec -i ratio-pg psql -U postgres -d ratio -v ON_ERROR_STOP=1 < acceptance/sample-load.sql
   ```
4. Site, in the `ratio/` folder of API5-Frontend: `npm ci`, create `apps/web/.env.local` with `VITE_API_URL=http://127.0.0.1:5000` and run `npm run dev`. Open `http://localhost:5173`.
5. Pipeline, only to work on the load: create the `.venv`, `pip install -r requirements.txt`, copy `.env.example` to `.env` and point `DATABASE_URL` at a database already migrated by the API. `python -m pipeline.sample` builds a load without reaching the sources.

### What CI checks

| Repository | Workflow and jobs | What it guarantees |
| --- | --- | --- |
| API5-Backend | `Backend CI`: `Backend checks`, `Database checks`, `Backend quality` | Build, unit tests (xUnit, Moq), database and integration tests against a real PostgreSQL 16 (Testcontainers), Sonar quality gate |
| API5-Backend and API5-Frontend | `Acceptance` | Full install on a Windows Server with IIS, empty database, sample load, search and theme answering through IIS, contract test and k6 load test |
| API5-Frontend | `Frontend CI`: `Frontend checks`, `Frontend quality` | Formatting, lint, types, tests (Vitest) and quality gate |
| API5-Pipeline | `Pipeline CI`: `Pipeline checks`, `Pipeline quality`, `Pipeline compatibility` | `ruff` and `pytest`; the API migrates a database, the Pipeline builds the sample, and `/health/ready` and `/api/themes` answer; the schema copy matches the migrations |
| Backend and Frontend | `Release` | Publishes the zip and the hash when the `main` CI passes, according to the `release:*` label |

The quality gate (Sonar way) requires an A rating in reliability, security and maintainability, at least 80% coverage on new code and at most 3% duplication. If CI or Acceptance turns red on a protected branch, whoever made the last merge reverts it first and investigates afterwards.

### Evolution rules

- **Database:** every structure change is a new migration `VNNN__description.sql`, with a unique number. Never edit or rename a migration that has already been applied; DbUp identifies the script by its name. Migrations only add: to remove something, the previous API version must stop using it first.
- **After a migration:** rewrite the Pipeline's schema copy (`scripts/refresh_test_schema.py`) and build a load on the new version. Production gets both together: the API release and the load for the same version.
- **Calculations:** score, percentages and aggregates live in database functions and materialised views. Changing a calculation means a new migration plus a new load.
- **Traceability:** every new number on screen needs a source, extraction date, scope and `n`; missing data is explained, never filled in.
- **No AI in the numbers:** no language model in the load or in the query.
- **Tests first:** development follows TDD (a failing `test:` commit, then the `feat:` or `fix:`).

### Where to change things

| I want to... | Where |
| --- | --- |
| Change text or a block on a screen | Frontend, `src/features/<screen>` |
| Show data that is already in the `dw` | Backend: contract in `Ratio.Application/Abstractions`, reader in `Ratio.Infrastructure/Persistence`, registration in `DependencyInjection.cs`, controller in `Ratio.Api/Controllers`. Frontend: `src/api` with a `zod` schema |
| Change a display rule with no database (unavailable data, citation) | Backend, `Ratio.Application` |
| Change a calculation | New migration in the Backend; schema copy and new load in the Pipeline |
| Bring data from a new source | Collector and model building in the Pipeline; migration for the new table in the Backend |
| Adjust search synonyms, theme groups or scholarship sources | `pipeline/data/` in the Pipeline, followed by a new load |
| Change the installation | Backend, `deploy/` |
| Change the monitoring | Backend, `observability/` and `Ratio.Api/Observability` |

### Open work

| Item | Status |
| --- | --- |
| Changed themes and the before and after of the STJ repetitive theme | In development on the `us42` and `us43` branches, outside `main`; in the Backend, they bring the migrations `V031` to `V035` |
| Load on the new schema version | Once these two features are in `main`, rewrite the schema copy in the Pipeline and publish the load on the new version |
| Monitoring after a version switch | Fix the Alloy probes' port, the services filter and the loss of `OpenTelemetry__Endpoint` on a version switch |
| Alerts | No alert rule exists |
| STF | In the product's scope, with no collector (it is not in DataJud) |
| Backup on Windows | Procedure tested only in a Linux container |
| Performance | P95 target below 500 ms not met on the homologation VM; no measurement on the production server |
| Release | The release workflow rebuilds the code instead of reusing the artifact tested in CI |
| Tab in the address | The tab open on the theme screen does not appear in the URL; planned, not delivered |

## 12. Troubleshooting

Always start with the log: the installation one (`C:\ProgramData\Ratio\logs\instalacao-*.log`), the API one (`ratio-A-*.log` or `ratio-B-*.log`) or the `psql` output. The scripts end every failure with "A operacao NAO foi concluida" and, in most cases, leave the previous version up and unchanged.

The messages are kept in Portuguese, as the scripts and the API print them.

### Installation and version switch

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| "execute como administrador" | Script without elevation | Run the `.bat`, which asks for elevation, in an RDP session |
| "existe uma instalacao no formato antigo (servico 'RatioApi')" | Installation from before the two-slot model | Remove the old service with help from the developers |
| "esta corrompido (sha256 nao confere)" or "chegou diferente da origem" | Incomplete file in the copy | Send the files again |
| "nao consegui conectar em host:porta" | PostgreSQL stopped or refusing the application server | Check the service, `pg_hba.conf` and the database firewall |
| "a senha ... esta errada" or "o banco ou o usuario ... nao existe" | Wrong connection details | Run again with `-ReconfigurarBanco` |
| "a extensao X nao esta instalada" | `CREATE EXTENSION` missing | The DBA creates `unaccent` and `pg_trgm` as superuser |
| "o usuario ... nao pode criar objetos" | The API user does not own the database | Make it the owner (`ALTER DATABASE ... OWNER TO ...`) |
| "a versao X nao subiu" with the last log lines | Database, extension, permission or migration failed | Read the log; if it says `A migration <script> falhou.`, call the developers |
| "A API nao chegou a gravar log" | Version files corrupted or incomplete | Send and install again |
| The API does not start with a "CET" error | Windows Server 2022 without the cumulative updates | Install the updates |
| "o site Ratio nao iniciou no IIS" | Port 80 taken by another site | Free port 80 |
| "a versao nova nao enxerga os dados" | The new version points to another database | Check the connection with `-ReconfigurarBanco` |
| "nao ha versao anterior guardada" | First installation or files removed | There is nothing to roll back to; reinstall the version you want |

### Data and load

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| `/health/ready` with 503 `sem carga publicada` | Database with no load | Apply the load for the installed schema version |
| `/health/ready` with 503 `banco inacessível` | PostgreSQL down or invalid connection | Check the database service and the connection |
| The load stops with "O banco não foi migrado pela API" | The API never started against this database | Start the API against it and apply again |
| The load stops with "Versão de schema diferente" | Load and API on different versions | Use the load built for the running API's schema version |
| The load fails with another error | Problem in the file or the database | Nothing changed in the database; keep the output and call whoever builds the loads. Do not retry without understanding it |
| The load went in with wrong data | Faulty load | Apply the previous load for the same version or restore the backup taken before |
| Old numbers after a load | API cache | Wait up to 60 s |
| `pg_restore` fails with `must be owner of extension pg_trgm` | Restore with the API user | Restore with the superuser |
| 503 answers with "O banco de dados está ocupado" | Connection pool exhausted or a transient error | Look at "Ratio · Banco" and the CPU; if it keeps happening, review the sizing |

### Monitoring

| Symptom | Cause | What to do |
| --- | --- | --- |
| "API no ar" and "Dado pronto" red while the API works | Alloy probes point to port 5000 | Known issue, fix open; check `/health` directly |
| Services panel does not show the API | Alloy filter does not cover `RatioApi-A` and `RatioApi-B` | Known issue, fix open |
| The API telemetry disappeared after a version switch | The installer deleted `OpenTelemetry__Endpoint` | Set it again on the active service and restart it |
| Panels with "No data" and 403 on POST or WebSocket | `preserveHostHeader` off in ARR | Turn it on |
| `/monitoramento/` opens Ratio | Rule in the site's `web.config` instead of `globalRules` | Move the rule to `globalRules` |
| Grafana Live does not connect | The WebSocket feature is missing | Install `Web-WebSockets` |
| `pg_up` = 0 | `RATIO_MONITOR_DSN` missing | Run `Initialize-PostgresMonitoring.ps1` |
| "Banco inacessível" right after restarting the API | The previous instance's series is still visible | Wait 5 minutes |
| Alloy stopped after the server restarts | The service starts before its dependencies | `Start-Service Alloy` |
| Script waits for the password forever | Run over remote access | Run it in an RDP console |

### When to escalate

Call the development team when a migration fails, when the load fails with an error that is not in this table, when a number looks wrong or when the database structure needs to change. Bring the log, the installed version (`C:\Ratio\estado.json`), the schema version and the name of the load applied.

## 13. Glossary and references

### Glossary

The code uses the English terms; the screen uses Portuguese.

| Term (on screen) | In the code | What it is |
| --- | --- | --- |
| Theme (*Tema*) | `theme`, `dim_theme` | What the user searches for: one or more TPU subjects grouped as a legal thesis. The key does not change between loads. Not to be confused with a repetitive theme |
| Subject (*Assunto*) | `subject`, `dim_subject` | The official classification of what the case is about, in the TPU |
| TPU | `tpu.json` | CNJ's Unified Procedural Tables (*Tabelas Processuais Unificadas*): classes, subjects and movements |
| DataJud | `datajud.py` | CNJ's public base with the cases and their movements; the source of the metrics |
| Movement (*Movimentação*) | `fact_case_event`, `dim_movement` | Each record of a case's progress; the outcome only appears here |
| Polarity (*Polaridade*) | `polarity` | Whose claim was granted: the plaintiff's or the appellant's. They are never added together |
| Judged case (*Julgado*) | `judged` | A case with an outcome that counts in the metric |
| Level, instance (*Grau, instância*) | `level` | First instance, second instance or superior court |
| Judging body (*Órgão julgador*) | `judging_body` | The court division, chamber, panel or section that decided |
| Divergent chamber (*Câmara divergente*) | `PanelDivergence` | A chamber 20 points or more away from its own court, with at least 5 judged cases |
| Strength of the position (*Força do entendimento*) | `strength` | A 0 to 100 score with the grade Consolidada, Dominante, Em formação or Divergente, from 10 judged cases |
| Qualified precedent (*Precedente qualificado*) | `precedent` | A binding summary, repetitive theme, IRDR, IAC or general repercussion. Today the base has the STJ repetitive themes |
| Ruling, headnote (*Acórdão, ementa*) | `ruling` | A panel's decision and its published summary |
| Legal scholarship (*Doutrina*) | `doctrine` | Academic law articles linked to the themes |
| Provenance (*Proveniência*) | `provenance` | The source and extraction date of each number |
| Scope (*Escopo*) | `scope` | The courts covered, declared on every screen with numbers |
| `dw` | schema | The Data Warehouse: the dimensional model the API reads |
| Load (*Carga*) | `ratio-load.sql` | The file that replaces the whole `dw` in the production database |
| Manifest (*Manifesto*) | `ratio-load.manifest.json` | Schema version, extraction date and counts of the load |
| Schema version (*Versão do schema*) | `V0NN`, `migrations.schema_versions` | The last migration applied; the load only goes into a database at that version |
| Migration | `VNNN__*.sql` | A script that creates or changes the database structure, applied by the API on startup |
| Slot | `RatioApi-A`, `RatioApi-B` | Each of the two API installations used in the version switch |
| Blue-green | — | A version switch where the new one starts next to the old one and only gets traffic after being checked |
| Liveness, readiness | `/health`, `/health/ready` | Probes: the API is up; the API has data to serve |

### Reference documentation

Every path below is in the [API-5](https://github.com/Concord-API/API-5) repository, under `Documentation` (Portuguese versions under `Documentation/pt_br`).

| Document | When to read it |
| --- | --- |
| `README.md` | Product vision and branch, commit and release rules |
| `Architecture/README.md` | Architecture in C4 levels and the decisions (ADR) |
| `Data/etl-documentation.md` | ETL sources, transformations, load and issues |
| `DevOps/README.md` | Overview of the DevOps process, from the code change to the server |
| `DevOps/deploy/README.md` | Installation, switching and rolling back versions, loads and API recovery |
| `DevOps/database/README.md` | Migrations, backup, restore and load recovery |
| `DevOps/monitoring/README.md` | Monitoring stack, dashboards and known issues |
| `DevOps/ci/README.md`, `DevOps/tests/README.md`, `DevOps/qa/README.md` | CI, tests and quality control |
| `Requirements/` | Functional and non-functional requirements |
| `Scrum/acceptance-criteria.md` | What each feature must meet |

In API5-Backend: `deploy/` (install scripts and their `README.md`) and `observability/` (monitoring scripts and `artifacts.json` with the pinned versions).
