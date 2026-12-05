# Monitoring

The Monitoring front shows how Ratio is doing on the client's server: whether the API is up, whether
the data is loaded, how long each route takes, the errors, the logs, the traces, the server and the
database. The API exports its telemetry over OpenTelemetry, and an open stack, installed on the
server itself, stores and shows everything in Grafana. The data never leaves the client.

See the portuguese(br) version [here](../../pt_br/DevOps/monitoring/README.md).

| | |
| --- | --- |
| Built by | `thiagosabreu` |
| Repositories | [API5-Backend](https://github.com/Concord-API/API5-Backend): API telemetry in [`Ratio/Ratio.Api/Observability/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api/Observability), stack in [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) and load test in [`acceptance/k6/`](https://github.com/Concord-API/API5-Backend/tree/main/acceptance/k6) |
| Tasks | [DVP-18](https://github.com/Concord-API/API-5/issues/264) to [DVP-31](https://github.com/Concord-API/API-5/issues/277), [DVP-40](https://github.com/Concord-API/API-5/issues/293), [DVP-42](https://github.com/Concord-API/API-5/issues/309) to [DVP-47](https://github.com/Concord-API/API-5/issues/314), [DVP-51](https://github.com/Concord-API/API-5/issues/318) to [DVP-53](https://github.com/Concord-API/API-5/issues/320), [DVP-60](https://github.com/Concord-API/API-5/issues/371), [DVP-75](https://github.com/Concord-API/API-5/issues/404) to [DVP-78](https://github.com/Concord-API/API-5/issues/407) (full list in [References](#references)) |
| Updated on | Dec 3, 2026 |

## Overview

The front does four things:

1. **Telemetry in the API:** the API (`service.name` = `ratio-api`) exports metrics, logs and traces
   over OpenTelemetry, only when `OpenTelemetry:Endpoint` is configured.
2. **Stack on the server:** Alloy receives the API telemetry and collects Windows, IIS, the services,
   PostgreSQL and the `/health` probes. Prometheus stores the metrics, Loki the logs and Tempo the
   traces.
3. **Dashboards:** Grafana shows six dashboards, versioned as code, published at `/monitoramento/`
   through IIS.
4. **Load test on the homologation environment:** k6 runs from a team machine against the
   homologation environment and sends the result to Prometheus, where it shows up on the
   "Ratio · Carga" dashboard.

Where the front fits in the process:

1. The API telemetry code goes inside the release zip (`ratio-api-<tag>-win-x64.zip`), like the rest
   of the API ([Backend release](../ci/README.md#backend-and-frontend-release)).
2. The `observability/` folder does **not** go in the release (DVP-54 was cancelled). Its scripts
   install the stack on the server.
3. When and in which order to install at the client belongs to the [Deploy](../deploy/README.md)
   front, in [DVP-68](https://github.com/Concord-API/API-5/issues/380), still open.

What the front depends on:

- **API:** `OpenTelemetry:Endpoint` (variable `OpenTelemetry__Endpoint`) pointing to the local
  Alloy.
- **The client's PostgreSQL:** the `pg_stat_statements` extension and the `ratio_monitor` role,
  created by `Initialize-PostgresMonitoring.ps1`.
- **The server's IIS:** URL Rewrite and ARR with the proxy on, `preserveHostHeader`, the WebSocket
  feature and a global rule for `/monitoramento/` (see
  [Configure IIS for Grafana](#configure-iis-for-grafana)).
- **Windows Server:** with the cumulative updates installed (see [Known issues](#known-issues)).

Who it talks to:

- **[CI](../ci/README.md) (`victorgsnogueira`):** the `Observability` workflow runs on the Backend
  PRs. The k6 inside `Acceptance` belongs to CI; the same `load.ts` runs here against the
  homologation environment.
- **[Deploy](../deploy/README.md) (`IsaacOliveiraSouza`):** installs the stack on the client's
  server, after the first deploy.

What breaks if the front stops:

- **The application does not break.** Without `OpenTelemetry:Endpoint`, the API exports nothing and
  works the same. With the endpoint configured and Alloy stopped, the API keeps answering and only
  the telemetry is lost.
- What is lost: the availability view (`/health` and `/health/ready`), the latency and errors per
  route, the central logs, the traces, the server and database metrics and the load test dashboard.
- The API file log keeps going, in `C:\ProgramData\Ratio\logs\`.

## What exists

### Stack components

The versions come from
[`observability/artifacts.json`](https://github.com/Concord-API/API5-Backend/blob/main/observability/artifacts.json).

| Item | Where it is | What it is for |
| --- | --- | --- |
| Prometheus `3.15.0` | `ratio-prometheus` service (WinSW), in `C:\Program Files\Ratio\observability\prometheus` | stores the metrics; receives them by remote write |
| Loki `3.7.8` | `ratio-loki` service (WinSW), in `C:\Program Files\Ratio\observability\loki` | stores the logs; receives them over OTLP at `/otlp` |
| Tempo `3.1.1` | `ratio-tempo` service (WinSW), in `C:\Program Files\Ratio\observability\tempo` | stores the traces |
| WinSW `2.12.0` | copied as `ratio-<component>.exe` into each folder | runs Prometheus, Loki and Tempo as Windows services |
| Alloy `1.20.1` | `Alloy` service (official installer, LocalSystem account) | collector: receives the API OTLP and collects Windows, IIS, services, PostgreSQL and the health probes |
| Grafana `13.2.3` | `Grafana` service (official MSI), in `C:\Program Files\GrafanaLabs\grafana` | dashboards |

### Scripts

All in Windows PowerShell 5.1, saved as UTF-8 with BOM.

| Item | Where it is | What it is for |
| --- | --- | --- |
| `Get-ObservabilityArtifacts.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | downloads the 6 artifacts in `artifacts.json` and checks the SHA256. Parameter: `-Destination` |
| `Install-Observability.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | installs or updates the stack. Requires administrator. Parameter: `-ArtifactsPath` |
| `Initialize-PostgresMonitoring.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | turns on `pg_stat_statements`, creates the `ratio_monitor` role and writes the DSN into the Alloy service. Requires administrator. Required: `-PostgresBin` and `-PostgresService`; optional: `-PostgresHost` (`127.0.0.1`), `-Port` (`5432`), `-Database` (`ratio`) and `-AdminUser` (`postgres`) |
| `Reset-GrafanaAdminPassword.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | changes the Grafana `admin` password. Requires administrator |
| `Observability.psm1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | functions used by the scripts: manifest, hash, WinSW, permissions, installers, Grafana password and service environment variables |
| `artifacts.json` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | manifest: name, version, file, URL and SHA256 of each artifact |
| `PSScriptAnalyzerSettings.psd1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | analyzer rules, including compatibility with 5.1 |
| `Observability.Tests.ps1` | [`observability/tests/`](https://github.com/Concord-API/API5-Backend/tree/main/observability/tests) | Pester tests for the scripts, configurations and dashboards |
| `Test-ObservabilityConfig.ps1` | [`observability/tests/`](https://github.com/Concord-API/API5-Backend/tree/main/observability/tests) | validates the configurations with the real binaries: `promtool check config`, `loki -verify-config`, `tempo -config.verify=true` and `alloy validate` |
| `Invoke-LoadTest.ps1` | [`acceptance/k6/`](https://github.com/Concord-API/API5-Backend/tree/main/acceptance/k6) | runs k6 against the homologation environment and sends the result to Prometheus. Parameters: `-BaseUrl` (required), `-K6Path` and `-ScriptPath` |
| `load.ts` | [`acceptance/k6/`](https://github.com/Concord-API/API5-Backend/tree/main/acceptance/k6) | the k6 script: search, theme detail and panels. 30 s ramping up to 100 users, 1 min at 100 and 15 s ramping down. Thresholds: `p(95)<500` ms, failures below 1% and checks above 99% |

### Configurations

| Item | Where it is on the server | What it is for |
| --- | --- | --- |
| [`alloy/config.alloy`](https://github.com/Concord-API/API5-Backend/blob/main/observability/alloy/config.alloy) | `C:\ProgramData\Ratio\observability\alloy\config.alloy` | the data path inside Alloy (see [How it works](#how-it-works)) |
| [`prometheus/prometheus.yml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/prometheus/prometheus.yml) | `C:\Program Files\Ratio\observability\prometheus` | only scrapes Prometheus itself; the rest arrives by remote write from Alloy |
| [`prometheus/ratio-prometheus.xml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/prometheus/ratio-prometheus.xml) | same | WinSW definition: `--storage.tsdb.retention.time=30d`, `--web.listen-address=127.0.0.1:9090` and `--web.enable-remote-write-receiver` |
| [`loki/loki.yml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/loki/loki.yml) | `C:\Program Files\Ratio\observability\loki` | `retention_period: 360h`, compactor with retention on, schema `v13` `tsdb` and no usage reporting |
| [`loki/ratio-loki.xml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/loki/ratio-loki.xml) | same | WinSW definition, with `LOKI_DATA_DIR` |
| [`tempo/tempo.yml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/tempo/tempo.yml) | `C:\Program Files\Ratio\observability\tempo` | receives OTLP gRPC on `127.0.0.1:4417`, `block_retention: 360h`, local storage and no usage reporting |
| [`tempo/ratio-tempo.xml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/tempo/ratio-tempo.xml) | same | WinSW definition, with `TEMPO_DATA_DIR` |
| [`grafana/custom.ini`](https://github.com/Concord-API/API5-Backend/blob/main/observability/grafana/custom.ini) | `C:\Program Files\GrafanaLabs\grafana\conf\custom.ini` | `127.0.0.1:3000`, `root_url` at `/monitoramento/` with `serve_from_sub_path`; offline (no usage reporting, update check, news feed, plugins, external snapshots, gravatar or public dashboards); a single account (no sign-up, no anonymous access, `password_policy = true`); home page `visao-geral.json` |
| [`grafana/provisioning/datasources/ratio.yaml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/grafana/provisioning/datasources/ratio.yaml) | `...\grafana\conf\provisioning\datasources` | data sources `Prometheus` (uid `prometheus`, default, `timeInterval: 60s`), `Loki` (uid `loki`, derived field `TraceID` → Tempo) and `Tempo` (uid `tempo`, `tracesToLogsV2` → Loki), all `editable: false` |
| [`grafana/provisioning/dashboards/ratio.yaml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/grafana/provisioning/dashboards/ratio.yaml) | `...\grafana\conf\provisioning\dashboards` | `ratio` provider: `Ratio` folder, `disableDeletion: true`, `allowUiUpdates: false`, rereads the folder `C:\ProgramData\Ratio\observability\grafana\dashboards` every 60 s |
| [`postgres/monitor.sql`](https://github.com/Concord-API/API5-Backend/blob/main/observability/postgres/monitor.sql) | run by `Initialize-PostgresMonitoring.ps1` | `CREATE EXTENSION pg_stat_statements` and the `ratio_monitor` role (`LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 5`, member of `pg_monitor`, with `CONNECT` on the database) |
| [`.github/workflows/observability.yml`](https://github.com/Concord-API/API5-Backend/blob/main/.github/workflows/observability.yml) | GitHub Actions, `windows-2025`, job `Observability checks` | runs on PRs to `main` and `us*` and on push to `main`, when `observability/**` or the workflow itself changes |

### Dashboards

They live in
[`observability/grafana/dashboards/`](https://github.com/Concord-API/API5-Backend/tree/main/observability/grafana/dashboards)
and show up in the "Ratio" folder in Grafana. The dashboard and panel titles are in Portuguese, as on
screen.

| File | Title and uid | What it shows |
| --- | --- | --- |
| `visao-geral.json` | "Ratio · Visão geral", `ratio-visao-geral` (home page) | API up and data ready (probes), DW state, age of the last load, requests per minute, P95, traffic by status, response time, 5xx errors and "Alertas ativos" (empty: there is no alert rule) |
| `api.json` | "Ratio · API", `ratio-api` | per route: requests, P95 and errors by status; .NET process (memory, garbage collections, pool threads); traces "Requisições acima de 1 s" and "Requisições com erro"; logs `{service_name="ratio-api"}` |
| `dados.json` | "Ratio · Dados", `ratio-dados` | DW state over time, age of the last load and searches with no result |
| `banco.json` | "Ratio · Banco", `ratio-banco` | database up, connections, size, cache hit, transactions, locks and the 10 queries with the most accumulated time (`pg_stat_statements`) |
| `servidor.json` | "Ratio · Servidor", `ratio-servidor` | CPU, memory, uptime, disk, network, IIS connections and requests per site and the state of the services |
| `carga.json` | "Ratio · Carga", `ratio-carga` | per k6 run (`testid`): virtual users, req/s, P95 and k6 failures, with the API and the database in the same interval. Empty in production |

### Metrics

| Metric | Where it comes from | What it measures |
| --- | --- | --- |
| `ratio_warehouse_availability` | API, meter `Ratio.Api` (`ratio.warehouse.availability`) | one point per `state` (`ready`, `empty`, `unavailable`); 1 on the current state. Reread every 60 s by `WarehouseMetricsService` |
| `ratio_warehouse_last_extraction_age_seconds` | API, meter `Ratio.Api` (`ratio.warehouse.last_extraction.age`) | seconds since the `MAX(extracted_at)` of `dw.fact_case_event`. Only exists in the `ready` state. Reread every 60 s |
| `ratio_search_empty_results_total` | API, meter `Ratio.Api` (`ratio.search.empty_results`) | searches with no theme, with no attribute at all: the searched text is never recorded |
| `http_server_request_duration_seconds` and the Kestrel and runtime metrics | API, meters `Microsoft.AspNetCore.Hosting`, `Microsoft.AspNetCore.Server.Kestrel` and `System.Runtime` | latency and volume per route, connections and process. The histogram goes up to 60 s (DVP-78) |
| `probe_success`, `probe_http_status_code` and `probe_duration_seconds` | Alloy, `job="integrations/blackbox/live"` (`/health`) and `job="integrations/blackbox/ready"` (`/health/ready`) | availability of the API and of the data |
| `windows_*` | Alloy, collectors `cpu`, `logical_disk`, `memory`, `net`, `os`, `service`, `system` and `iis` | server, IIS and services. The services are filtered by the regex `ratio-.*`, `postgresql.*`, `Alloy`, `Grafana`, `W3SVC` and `WAS` |
| `pg_*`, including `pg_up` and `pg_stat_statements_*` | Alloy, with `include_query = true`, `limit = 50` and `query_length = 200` | database. The query text comes normalized by PostgreSQL, with `$1`, `$2` |

### Ports, folders and URLs

Everything listens on `127.0.0.1` only:

| Port | Use |
| --- | --- |
| 4317 | Alloy, OTLP gRPC: input from the API |
| 12345 | Alloy: UI and `/-/ready` |
| 9090 | Prometheus |
| 3100 and 9096 | Loki, HTTP and gRPC |
| 3200 and 9097 | Tempo, HTTP and gRPC |
| 4417 | Tempo, OTLP gRPC: input from Alloy |
| 3000 | Grafana |
| 5432 | PostgreSQL |

The API listens on ports 5001 and 5002, one per slot (see the [Deploy](../deploy/README.md) doc).
The Alloy probes still point to port 5000 (see [Known issues](#known-issues)).

| Folder | What it holds | Retention |
| --- | --- | --- |
| `C:\ProgramData\Ratio\observability\prometheus\data` | Prometheus data | 30 days |
| `C:\ProgramData\Ratio\observability\loki\data` (`chunks`, `rules`, `compactor`) | Loki data | 15 days |
| `C:\ProgramData\Ratio\observability\tempo\data` (`wal`, `blocks`) | Tempo data | 15 days |
| `C:\Program Files\GrafanaLabs\grafana\data\grafana.db` | Grafana users and preferences | does not apply |
| `C:\ProgramData\Ratio\observability\<prometheus\|loki\|tempo>\logs` | WinSW logs | 8 files of 10 MB |
| `C:\ProgramData\Ratio\observability\grafana\dashboards` | the dashboard `.json` files | does not apply |
| `C:\ProgramData\GrafanaLabs\Alloy\data` | Alloy data, created by the installer | not in the code: seen on the homologation service |

URLs:

- Grafana: `http://<server>/monitoramento/` through IIS; on the server itself,
  `http://127.0.0.1:3000/monitoramento/`.
- Readiness: `http://127.0.0.1:9090/-/ready`, `http://127.0.0.1:3100/ready`,
  `http://127.0.0.1:3200/ready`, `http://127.0.0.1:12345/-/ready` and
  `http://127.0.0.1:3000/api/health`.

### Homologation

The client's environment is simulated on VMs, for testing only. Deploy and Monitoring have one each:
the monitoring VM is separate from the `ratio-ws` VM of [Deploy](../deploy/README.md).

| Item | Where it is | What it is for |
| --- | --- | --- |
| Monitoring VM | created by `thiagosabreu`, outside any repository | Windows Server 2022 evaluation, with 4 vCPU and 8 GB, where the stack was installed and validated (DVP-52 and DVP-53) and the load test runs against. On it, the API runs as the `ratio-api` service, on port 5000 |

### Credentials and variables

Only the name and where it lives: no value is in the repository.

| Item | Where it is | What it is for |
| --- | --- | --- |
| `OpenTelemetry:Endpoint` / `OpenTelemetry__Endpoint` | environment variable of the API services (see [Deploy](../deploy/README.md)) | turns the export on; expected value: the local Alloy, `http://127.0.0.1:4317` |
| `RATIO_MONITOR_DSN` | `Environment` of the `Alloy` service, in `HKLM\SYSTEM\CurrentControlSet\Services\Alloy` | DSN of `ratio_monitor`. Without it, Alloy uses a fallback DSN with no password, and `pg_up` stays at 0 |
| `ratio_monitor` password | generated by `Initialize-PostgresMonitoring.ps1`, 32 random characters | only exists inside `RATIO_MONITOR_DSN` |
| Grafana `admin` password | typed by whoever installs, on the first install or in `Reset-GrafanaAdminPassword.ps1` | policy: 12 characters, with uppercase, lowercase, number and symbol. Kept by the client |
| `postgres` password | asked by `Initialize-PostgresMonitoring.ps1` | not stored |
| `LOKI_DATA_DIR` and `TEMPO_DATA_DIR` | WinSW XML | data folders |
| `K6_PROMETHEUS_RW_SERVER_URL` and `K6_PROMETHEUS_RW_TREND_STATS` | set by `Invoke-LoadTest.ps1` at run time | where k6 sends the result and which statistics |

## How it works

### Triggers

- Collection runs on its own: the services start with Windows and Alloy collects every 1 min.
- The API exports when it starts with `OpenTelemetry:Endpoint` configured.
- The load test is run by hand, from a team machine, against the homologation environment.

### Data path

1. The API sends metrics, logs and traces over OTLP gRPC to Alloy, on `127.0.0.1:4317`.
2. Alloy batches them (`otelcol.processor.batch`) and sends:
   - the metrics, converted by `otelcol.exporter.prometheus`, to Prometheus by remote write
     (`/api/v1/write`);
   - the logs to Loki, at `http://127.0.0.1:3100/otlp`;
   - the traces to Tempo, at `127.0.0.1:4417`.
3. Every 1 min, Alloy collects the embedded exporters and sends them to Prometheus by remote write:
   - `blackbox`: `/health` and `/health/ready`, with a 5 s timeout;
   - `windows`;
   - `postgres`, with `RATIO_MONITOR_DSN`.
4. Grafana queries Prometheus, Loki and Tempo. IIS forwards `/monitoramento/` to `127.0.0.1:3000`.
5. In the load test, k6 sends the result (`experimental-prometheus-rw`) to
   `<homologation>/k6-metricas`. Only on the homologation environment, IIS forwards to Prometheus the
   `POST`s coming from the allowed IPs. The result shows up on "Ratio · Carga", with `testid` = the
   date and time of the run.

```mermaid
flowchart TD
    API["API ratio-api"] -->|"OTLP gRPC :4317<br/>metrics, logs and traces"| ALLOY["Alloy"]
    ALLOY -->|"remote write"| PROM["Prometheus :9090<br/>30 days"]
    ALLOY -->|"OTLP HTTP /otlp"| LOKI["Loki :3100<br/>15 days"]
    ALLOY -->|"OTLP gRPC :4417"| TEMPO["Tempo :3200<br/>15 days"]
    ALLOY -.->|"every 1 min"| COLETA["/health probes,<br/>Windows, IIS, services<br/>and PostgreSQL"]
    GRAF["Grafana :3000"] --> PROM
    GRAF --> LOKI
    GRAF --> TEMPO
    USER["User on the client's network"] -->|"/monitoramento/"| IIS["IIS"]
    IIS --> GRAF
    K6["k6, team machine"] -->|"/k6-metricas<br/>homologation only"| IIS
    IIS -.->|"POST /api/v1/write"| PROM
```

### In the API

- **Without an endpoint:** `AddRatioObservability` only registers `SearchMetrics` and turns on no
  exporter.
- **Metrics:** meters `Microsoft.AspNetCore.Hosting`, `Microsoft.AspNetCore.Server.Kestrel`,
  `System.Runtime` and `Ratio.Api`, with explicit buckets on `http.server.request.duration`, from
  0.005 s to 60 s.
- **Traces:**
  - `ParentBasedSampler(RequestRootSampler)`: only an HTTP server span starts a trace;
  - `AddAspNetCoreInstrumentation` without the `/health*` routes;
  - `AddSource("Npgsql")`: each database command shows up as a child of the request;
  - `url.query` reaches Tempo as `?q=Redacted`.
- **Logs:** Serilog with `ReadFrom.Configuration` and `writeToProviders: true`. `ClearProviders`
  removes the Windows Event Log. The OTLP uses `IncludeFormattedMessage = true`, and the file has
  `{TraceId} {SpanId}` in the `outputTemplate` of `appsettings.json`.
- **Contract pinned by tests:**
  [`TelemetryContractTests.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.Tests/Observability/TelemetryContractTests.cs)
  covers the names, units and attributes of the metrics, `service.name`, the spans and keeping the
  searched text out of metrics, logs and spans.

### Dashboards

`Install-Observability.ps1` copies the `.json` files to the server. Grafana rereads the folder every
60 s, and a change made on screen is not saved (`allowUiUpdates: false`).

## Decisions

### OpenTelemetry in the API and an open stack on the client's server

- **Context:** the server is a Windows machine on the client's network.
- **Alternatives:** not recorded.
- **Why:** open tools, with no license and no cloud; the data never leaves the client.
- **Consequences:** the team maintains six components, with pinned versions.

### The `observability/` folder inside API5-Backend

- **Context:** where to keep the scripts and the configurations.
- **Alternatives:** a new repository.
- **Why:** it is versioned together with the API, which defines the metrics the dashboards use.
- **Consequences:** the `Observability` workflow runs in the Backend.

### Pinned versions, with SHA256, in `artifacts.json`

- **Context:** the installation must be repeatable and work without internet on the server.
- **Alternatives:** downloading the latest version at install time.
- **Why:** each file can be checked and installed offline. The rule is to use the version that has
  been out for about a month.
- **Consequences:** updating means editing the manifest. WinSW publishes no checksum: its SHA256 was
  computed from the official download.

### Everything listens on `127.0.0.1` only

- **Context:** security, on a single server.
- **Alternatives:** Grafana on `0.0.0.0` with a firewall; an IIS site of its own, on another port.
- **Why:** the only outside access is Grafana, through IIS.
- **Consequences:** k6 needs the `/k6-metricas` rule on the homologation IIS.

### Telemetry only with `OpenTelemetry:Endpoint` configured (DVP-18)

- **Context:** the application cannot depend on the monitoring.
- **Alternatives:** export always on.
- **Why:** the API runs the same without the stack.
- **Consequences:** without the variable, the API dashboards stay empty.

### Prometheus, Loki and Tempo through WinSW, as `NT AUTHORITY\LocalService`

- **Context:** none of the three has a Windows service installer.
- **Alternatives:** not recorded.
- **Why:** WinSW restarts the service on its own and rotates the logs.
- **Consequences:** the write permission uses the SID `S-1-5-19`, which does not depend on the
  Windows language. Alloy and Grafana use the official installers, and Alloy runs as LocalSystem,
  because collecting Windows needs it.

### Alloy configuration in `C:\ProgramData\Ratio\observability\alloy\`

- **Context:** the Alloy installer accepts `/CONFIG=`.
- **Alternatives:** not recorded.
- **Why:** the path has no spaces.
- **Consequences:** the script copies the configuration before running the installer.

### Grafana offline, with a single `admin` account (DVP-28)

- **Context:** the client's server has no guaranteed internet.
- **Alternatives:** the default configuration, which logs about 20 network errors on startup.
- **Why:** it starts with no errors and no extra account.
- **Consequences:** the password is set on the first install and changed with
  `Reset-GrafanaAdminPassword.ps1`.

### Grafana at `/monitoramento/` through IIS (DVP-51)

- **Context:** the client accesses it through the same port as the application.
- **Alternatives:** an IIS site just for Grafana, on another port; Grafana straight on the network.
- **Why:** a single port, HTTPS and access restriction in one place, and Grafana stays on
  `127.0.0.1`.
- **Consequences:** `root_url` and `serve_from_sub_path` in `custom.ini`; IIS needs a global rule,
  `preserveHostHeader` and WebSocket.

### The stack does not configure IIS

- **Context:** the server's IIS belongs to the client (confirmed by `thiagosabreu` on Nov 19, 2026).
- **Alternatives:** an IIS script in the `observability/` folder.
- **Why:** whoever prepares IIS on the server is the [Deploy](../deploy/README.md) installer, which
  the client's IT runs.
- **Consequences:** this front delivers the IIS requirements for Grafana (see
  [Configure IIS for Grafana](#configure-iis-for-grafana)); the Deploy installer does not cover all
  of them yet (DVP-68).

### The searched text is never recorded (LGPD)

- **Context:** a search may contain personal data.
- **Alternatives:** does not apply.
- **Why:** privacy.
- **Consequences:** `ratio.search.empty_results` has no attribute, `url.query` is redacted,
  `pg_stat_statements` brings the normalized queries and the contract tests pin all this.

### Traces only from HTTP requests, without `/health` (DVP-43)

- **Context:** the probes run every minute.
- **Alternatives:** not recorded.
- **Why:** not filling Tempo with probes.
- **Consequences:** there is no trace of background work, such as the migration and the reading of
  the DW metrics.

### Logs only to the file and to OTLP, out of the Event Log (DVP-40)

- **Context:** as a Windows service, every request went to the Event Log.
- **Alternatives:** not recorded.
- **Why:** the Event Log is not the place for request logs.
- **Consequences:** a change to logging must be tested with the API running as a service.

### Dashboards as code, with no editing on screen

- **Context:** homologation and production must have the same panels.
- **Alternatives:** not recorded.
- **Why:** the source is the repository.
- **Consequences:** a change made on screen is lost.

### `timeInterval: 60s` on the Prometheus data source

- **Context:** collection and export happen every 1 min.
- **Alternatives:** not recorded.
- **Why:** `$__rate_interval` comes out right.
- **Consequences:** a short load test shows up with few points.

### 30 days of retention in Prometheus and 15 in Loki and Tempo

- **Context:** the disk space on the client's server.
- **Alternatives:** not recorded.
- **Why:** the reason for the numbers was not recorded, and the disk measurement was cancelled
  (DVP-55).
- **Consequences:** the disk sizing was not measured (see [Carrying on](#carrying-on)).

### k6 never runs in production, and homologation only has what ships in the release (DVP-60)

- **Context:** measure performance without changing production.
- **Alternatives:** k6 inside the server; `load.ts` inside `observability/`; the monitoring package in
  the release; a scheduled task; a GitHub runner.
- **Why:** the homologation environment keeps no clone of the repository, and k6 only reaches it
  through IIS.
- **Consequences:** k6 runs from a team machine, with the clone; only homologation has the
  `/k6-metricas` rule; `Invoke-LoadTest.ps1` has no test and no CI step.

### Fixes that came out of the load test (DVP-75 to DVP-78)

- **Context:** with 100 users, a chain happened: slow queries on every search, stuck connections,
  the pool grew to 76 connections, the CPU went to 100%, `TimeoutException` when opening a
  connection and a 500 response.
- **Alternatives:** not recorded.
- **Why:** each fix breaks one link of the chain:
  - DVP-75: keep the search filter options until the next load (`CachedCourtLevelReader`,
    `CachedCourtCaseCountReader` and `PublishedLoadVersion`, which checks the load version every
    60 s);
  - DVP-76: expand the synonyms once per search (migration `V027__expand_search_query_once.sql`);
  - DVP-77: `Maximum Pool Size` defaults to 40, and `DatabaseUnavailableHandler` answers 503 with
    `Retry-After: 5` for a transient `NpgsqlException`;
  - DVP-78: histogram buckets up to 60 s; before, the P95 got stuck at 10 s.
- **Consequences:** measured before and after on homologation (see
  [Run the load test against homologation](#run-the-load-test-against-homologation)).

## How to

### Install the stack on a new server

**When:** after the first deploy of the API. At the client, the IT runs it, in the order of the
[Deploy](../deploy/README.md) doc.

**Before you start:**

- Windows Server with the cumulative updates installed.
- Local administrator, on an interactive console (RDP). The scripts use `Read-Host -AsSecureString`,
  which does not read redirected input and does not work over remoting.
- PostgreSQL installed, with the `ratio` database, and the API installed as a service.
- The Backend `observability/` folder, at the same commit as the API.

1. On a machine with internet (at the client, the secondary machine), download the artifacts:
   ```powershell
   .\observability\Get-ObservabilityArtifacts.ps1 -Destination <folder>
   ```
   Expected output: `Artefatos conferidos em '<folder>'.` Take the folder and `observability/` to
   the server.
2. On the server, as administrator, install the stack. The first time, the script asks for and
   confirms the Grafana `admin` password:
   ```powershell
   .\observability\Install-Observability.ps1 -ArtifactsPath <folder>
   ```
   Expected output: `Observabilidade instalada:` with the versions and
   `Grafana em http://127.0.0.1:3000/monitoramento/, usuário admin...`.
3. Turn on the PostgreSQL monitoring. The script asks for the `postgres` password and, if
   `pg_stat_statements` is not in `shared_preload_libraries`, restarts the PostgreSQL service:
   ```powershell
   .\observability\Initialize-PostgresMonitoring.ps1 -PostgresBin '<PostgreSQL bin folder>' -PostgresService '<PostgreSQL service>'
   ```
   Expected output: `Monitoramento do PostgreSQL pronto: ...`.
4. Set `OpenTelemetry__Endpoint=http://127.0.0.1:4317` on both API services and restart the active
   one, as in the [Deploy](../deploy/README.md) doc. Until DVP-68 is done, this value is lost on
   every version swap.
5. Ask the client's IT for the IIS configuration (see
   [Configure IIS for Grafana](#configure-iis-for-grafana)).

**How to check:** see [How to tell it is working](#how-to-tell-it-is-working).

**How to undo:** there is no uninstall script, and the manual procedure was not tested.

### Update a component version

**When:** to change the version of Prometheus, Loki, Tempo, Alloy, Grafana or WinSW.

**Before you start:** the new version and the SHA256 of the official file.

1. In `observability/artifacts.json`, change the component's `version`, `file`, `url` and `sha256`.
2. Open a PR. The `Observability` workflow downloads the new file, validates the configurations with
   the new binary and runs Pester and PSScriptAnalyzer.
3. On the server, run `Get-ObservabilityArtifacts.ps1` and `Install-Observability.ps1` again. The
   script stops the WinSW services, overwrites the binaries and keeps the data. It does not ask for
   the Grafana password if `grafana.db` already exists, and it keeps `RATIO_MONITOR_DSN` (checked on
   a reinstall on the VM).

**How to check:** the script output lists the versions; then see
[How to tell it is working](#how-to-tell-it-is-working).

**How to undo:** put `artifacts.json` back to the previous version and reinstall. Downgrade was not
tested.

### Add a new metric to the API

**When:** for a new business or technical indicator.

**Before you start:** the .NET SDK at the version in the Backend `global.json`.

1. Create the instrument on the `Ratio.Api` meter (`WarehouseMetrics.MeterName`), as in
   `SearchMetrics.cs`. That meter is already in the `Meters` list of `ObservabilityExtensions.cs`.
2. Never use user text as an attribute.
3. Remember the name in Prometheus: `_` instead of `.`, the unit suffix and `_total` on counters. For
   example, `ratio.search.empty_results` becomes `ratio_search_empty_results_total`.
4. Add the metric to `TelemetryContractTests`.
5. Use the metric on a dashboard (see [Add or change a dashboard](#add-or-change-a-dashboard)).

**How to check:** `dotnet test` filtered by `Observability` passes; then, in Prometheus, querying the
new name returns data.

**How to undo:** revert the PR.

### Add or change a dashboard

**When:** for a new panel or a new query.

**Before you start:** Pester 5.7.1.

1. Edit the `.json` in `observability/grafana/dashboards/`, following the rules Pester checks:
   - the `uid` starts with `ratio-`;
   - the data sources are only `prometheus`, `loki` or `tempo`;
   - every `rate` uses `$__rate_interval`;
   - the health routes stay out of the HTTP metrics.
2. Run the tests:
   ```powershell
   Invoke-Pester -Path observability/tests
   ```
3. On the server, copy the `.json` to `C:\ProgramData\Ratio\observability\grafana\dashboards`, or
   run `Install-Observability.ps1`, which deletes and copies all the `.json` files again. Grafana
   rereads within 60 s.

**How to check:** open the dashboard; no panel shows "No data" without a reason.

**How to undo:** put the previous file back in the folder.

The dashboards are maintained by editing the `.json` by hand. The script that generated the first
version stayed outside the repositories and is not part of the delivery.

### Change the Grafana admin password

**When:** the password was lost or needs to be changed.

**Before you start:** administrator on the server, on an interactive console.

1. Run:
   ```powershell
   .\observability\Reset-GrafanaAdminPassword.ps1
   ```
2. Type the password twice: 12 characters, with uppercase, lowercase, number and symbol.
   Expected output: `Senha do admin do Grafana trocada.`

**How to check:** logging in at `/monitoramento/` works with the new password, and the old one
fails.

**How to undo:** run the script again, with the previous password.

### Run the load test against homologation

**When:** to measure performance after a change. Never in production.

**Before you start:** a clone of API5-Backend; k6 on the `PATH` or in `-K6Path` (homologation was
validated with k6 `2.3.0`); your machine on the list of allowed IPs of the homologation IIS
`k6-metricas` rule.

1. Run:
   ```powershell
   .\acceptance\k6\Invoke-LoadTest.ps1 -BaseUrl http://<homologation>
   ```
   The first line shows `Execução do k6: <testid>.`
2. In the homologation Grafana, open "Ratio · Carga" and pick the run.
3. Read the exit code: 99 means a `load.ts` threshold failed. Today `p(95)<500` ms fails.

Results on the monitoring VM (see [Homologation](#homologation)):

| Run | vCPU | Requests | Failures | P95 |
| --- | --- | --- | --- | --- |
| Nov 19, 2026 | 2 | not recorded | 2.65% to 6.6% | 17 s |
| Nov 19, 2026 | 4 | not recorded | 0% | 6.5 s to 8.7 s |
| Nov 26, 2026, after DVP-75 to DVP-78 and the V030 load | 4 | 2,760 | 0% | 7.01 s |

**How to check:** on the dashboard, the virtual users go up to 100, and the API and the database show
the load in the same interval.

**How to undo:** does not apply. The k6 data leaves Prometheus with the 30-day retention.

### Investigate a slowdown through the traces and the logs

**When:** the P95 went up or 5xx errors show up.

**Before you start:** access to Grafana.

1. On "Ratio · Visão geral", look at the P95 and the 5xx errors.
2. On "Ratio · API", look at "P95 por rota" and "Erros por rota e status".
3. In the "Requisições acima de 1 s" table, open the trace. The Npgsql spans show each SQL command,
   with its parameters.
4. On the span, "Logs" opens Loki with the same `trace_id`; in Loki, the "TraceID" field goes back to
   the trace.
5. On "Ratio · Banco", look at "Consultas com mais tempo acumulado no período".
6. In the API log file, search for the `TraceId` or the `SpanId`.

**How to check:** the slow route and query show up in the trace.

**How to undo:** does not apply, because nothing is changed.

### Validate the configuration before the PR

**When:** before opening a PR that changes `observability/`.

**Before you start:** Pester 5.7.1, PSScriptAnalyzer 1.24.0 and `7z`, to extract Alloy.

1. Run the tests:
   ```powershell
   Invoke-Pester -Path observability/tests
   ```
2. Run `Invoke-ScriptAnalyzer` with `-Settings observability/PSScriptAnalyzerSettings.psd1`, **one
   file at a time**.
3. Validate the configurations with the real binaries:
   ```powershell
   .\observability\tests\Test-ObservabilityConfig.ps1 -ArtifactsPath <folder>
   ```

**How to check:** the three steps finish with no error, like the `Observability` workflow.

**How to undo:** does not apply.

### Configure IIS for Grafana

**When:** at install time, by the client's IT.

**Before you start:** administrator on the server.

1. URL Rewrite and ARR with the proxy on (`system.webServer/proxy`, `enabled = true`) and
   `preserveHostHeader = true`. The [Deploy](../deploy/README.md) installer already does this.
2. Install the `Web-WebSockets` feature, which Grafana Live uses.
3. Create the rule in `globalRules`, in `applicationHost.config`:
   - `match url="^monitoramento(/.*)?$"`;
   - `action type="Rewrite" url="http://127.0.0.1:3000/monitoramento{R:1}"`;
   - `stopProcessing="true"`.

   It must be in `globalRules` to run before the rule in the site `web.config`, which sends
   everything that is not a file to `index.html`.
4. Only on homologation, for k6:
   - the global rule `k6-metricas`: `^k6-metricas/?$`, `POST` only, from the allowed IPs only, with a
     Rewrite to `http://127.0.0.1:9090/api/v1/write`;
   - the global rule `k6-metricas-bloqueio`, which answers 403 to the rest.

**How to check:** `http://<server>/monitoramento/` opens the Grafana login, and the panels load after
logging in.

**How to undo:** delete the rule from `globalRules`.

## How to tell it is working

- **Services** `ratio-prometheus`, `ratio-loki`, `ratio-tempo`, `Alloy` and `Grafana` `Running` and
  automatic, and the active API service too:
  ```powershell
  Get-Service ratio-prometheus, ratio-loki, ratio-tempo, Alloy, Grafana, RatioApi-A, RatioApi-B
  ```
- **Readiness:** `http://127.0.0.1:9090/-/ready`, `http://127.0.0.1:3100/ready`,
  `http://127.0.0.1:3200/ready`, `http://127.0.0.1:12345/-/ready` and
  `http://127.0.0.1:3000/api/health` answer 200.
- **Prometheus:** the scrape targets show only Prometheus itself, because the rest arrives by remote
  write. Check by query:
  - `probe_success{job="integrations/blackbox/live"}` and
    `probe_success{job="integrations/blackbox/ready"}` = 1;
  - `pg_up` = 1. If it is 0, `RATIO_MONITOR_DSN` or the role is missing;
  - `ratio_warehouse_availability{state="ready"}` = 1;
  - `windows_service_state{state="running"}` with the services above;
  - `http_server_request_duration_seconds_count` with the `http_route` label.
- **Loki:** `{service_name="ratio-api"}` returns the request lines.
- **Tempo:** the search `{resource.service.name="ratio-api"}` returns traces of `GET api/themes`, and
  none of `/health`.
- **Grafana:** `http://<server>/monitoramento/` opens the login; after it, "Ratio · Visão geral"
  shows "API no ar" and "Dado pronto" green, and the six dashboards are in the "Ratio" folder.
- **Alloy:** the UI at `http://127.0.0.1:12345` shows healthy components.
- **CI:** the `Observability` workflow is green on the Backend `main`.

## Known issues

| Symptom | Cause | What to do |
| --- | --- | --- |
| "API no ar" and "Dado pronto" red with the API working | the `config.alloy` probes point to `127.0.0.1:5000`, and in the deploy the API is on 5001 or 5002 | not fixed yet; it is in [DVP-68](https://github.com/Concord-API/API-5/issues/380) |
| The services panel does not show the API | the Alloy service filter does not match `RatioApi-A` or `RatioApi-B` | not fixed yet; it is in DVP-68 |
| The API telemetry stops arriving after a version swap | the Deploy installer rewrites the service variables without `OpenTelemetry__Endpoint` | set it again on the active service; the fix is in DVP-68 |
| Grafana login works, but the panels show "No data" and every `POST` and the WebSocket get 403 through `/monitoramento/` | without `preserveHostHeader`, Grafana receives `Host: 127.0.0.1:3000`, and the CSRF protection refuses | turn on `preserveHostHeader` in ARR |
| `/monitoramento/` opens the application | the Grafana rule is in the site `web.config`, and the application rule catches it first | put the rule in `globalRules` |
| Grafana Live does not connect | the IIS WebSocket feature is missing | install `Web-WebSockets` |
| The script hangs waiting for the password | `Read-Host -AsSecureString` does not read redirected input; over remoting or PowerShell Direct, the script hangs | run `Install-Observability.ps1` (first time), `Initialize-PostgresMonitoring.ps1` and `Reset-GrafanaAdminPassword.ps1` on a console, over RDP |
| The API does not start: "Your Windows doesn't fully support CET" | .NET 10 on a Windows Server 2022 without updates; `-p:CETCompat=false` did not help | install the cumulative updates (it worked with build 20348.5622) |
| `pg_up` = 0 right after the install | `RATIO_MONITOR_DSN` does not exist yet, and Alloy uses the fallback DSN with no password | run `Initialize-PostgresMonitoring.ps1` |
| "Estado do DW" shows "Banco inacessível" without the database being down | the panel adds `max(ready)*1 + max(empty)*2 + max(unavailable)*3`; on an API restart, the previous instance's series stays for up to 5 min, and two instances in different states give 3 | wait 5 min. The fix (computing from the latest instance only) has no task |
| Duplicated series for a few minutes after restarting the API | each restart creates a new `service.instance.id` | the dashboards aggregate (`max`, `sum`); do the same on a new panel |
| "Idade da última carga" shows weeks right after a load | the metric measures the age of the data extracted from DataJud (`MAX(extracted_at)`), not the date the load entered the database | expected; only a new pipeline extraction lowers it |
| "Erros por rota e status" empty with few errors | a new error series is born with its final value, and `rate()` only shows from the second error on the same route | expected |
| On the load dashboard, the k6 lines stay flat for a few minutes after the test | Prometheus repeats the last value for up to 5 min | take the end of the test where the lines go flat |
| k6 shows "Failed to send the time series data to the endpoint" | the homologation CPU was at its limit during the test | the points arrived anyway; keep the default 5 s interval (with 15 s, 6 sends failed and only 4 points arrived) |
| A short load test with few points on the chart | `timeInterval: 60s` and 1 min collection | run tests of several minutes |
| Alloy stopped after boot on homologation | the service starts before its dependencies on a slow VM | `Start-Service Alloy`. On the VM it was fixed by hand; it is not in the script |
| PSScriptAnalyzer reports nothing | with several comma-separated files in `-Path`, it analyzes nothing and does not warn | run one file at a time, like the workflow |
| A script breaks on Windows PowerShell 5.1 | file without BOM or with LF, or `$PSScriptRoot` in a `param()` default value, where it arrives empty | save as UTF-8 with BOM and CRLF and resolve the default in the script body. With Git on Windows, use `git -c core.autocrlf=false add` on the `.ps1` and `.psm1` files |
| The .NET tests send data to a local stack that is up | the tests use `http://127.0.0.1:4317`, which is the real Alloy | do not run `dotnet test` with a local stack on |
| P95 stuck at 10 s on the panels | the largest histogram bucket was 10 s | already fixed in DVP-78 |
| Search with 500 and `TimeoutException` in `RawOpen` under load | unbounded pool and slow queries on every search | already fixed in DVP-75 to DVP-77: pool of 40 and 503 with `Retry-After` |
| Every API request written to the Event Log | `writeToProviders: true` passed it on to the service's `EventLogLogger` | already fixed in DVP-40 |

## Carrying on

**Left halfway:**

- **The install at the client.** The stack was never installed on the client's real server, only on
  the monitoring VM. Installing and checking it on the Deploy VM, with the two slots, is an item of
  [DVP-68](https://github.com/Concord-API/API-5/issues/380), still open, which also fixes the Alloy
  probes, the service filter and `OpenTelemetry__Endpoint`. How the `observability/` folder reaches
  the server and in which order to install are in the [Deploy](../deploy/README.md) doc.
- **Grafana through `/monitoramento/` was only tested from the team's own PC**, with port forwarding
  to the VM. Opening it from another machine on the network, and with HTTPS, is still missing.

**Cancelled tasks:**

- [DVP-48](https://github.com/Concord-API/API-5/issues/315) and
  [DVP-49](https://github.com/Concord-API/API-5/issues/316): the proxy access log in Alloy and its
  retention. Today IIS only shows up through counters (`windows_iis_*`).
- [DVP-50](https://github.com/Concord-API/API-5/issues/317): alert rules. There are none; the
  "Alertas ativos" panel stays empty.
- [DVP-54](https://github.com/Concord-API/API-5/issues/321): the `observability/` folder in the
  release package.
- [DVP-55](https://github.com/Concord-API/API-5/issues/322): measuring the stack's RAM, disk and
  retention. The consumption over days was never observed.
- [DVP-56](https://github.com/Concord-API/API-5/issues/323) to
  [DVP-58](https://github.com/Concord-API/API-5/issues/325): the documentation, the manuals and the
  checks in the install rehearsal. This doc covers the documentation.

**Accepted limitations:**

- Collection happens every 1 minute.
- Traces come only from HTTP requests.
- The "Ratio · Carga" dashboard goes to production and stays empty there.
- There is no uninstall by script.
- Some adjustments exist only on the monitoring VM and stay there: Alloy starting after boot, the
  IIS `k6-metricas` rule and the 5 s interval on the k6 charts.

**Suggested improvements:**

- Fix the "Estado do DW" formula to use only the latest API instance.
- An uninstall script.
- Measure the disk after 30 days and review the retention.

**Not defined yet:**

- Whether the client will need another value in Grafana's `domain`. It was left at the default
  (`localhost`) and worked with the forwarded `Host`.
- The reason for the retention numbers (30 and 15 days).
- The cause of the pool exhaustion in DVP-77 was not proven by direct measurement: `log_connections`
  was missing during a load.

**Access for whoever takes over:**

- Local administrator on the server, over RDP (at the client, the IT has it).
- The Grafana `admin` account.
- The `postgres` password, only to run `Initialize-PostgresMonitoring.ps1`. The `ratio_monitor`
  password does not need to be known: it lives in `RATIO_MONITOR_DSN`.
- Write access to API5-Backend.
- On homologation, the IP allowed in the `k6-metricas` rule.

## References

**Tasks and PRs** (issues in API-5, PRs in API5-Backend):

| Task | Done by | PR |
| --- | --- | --- |
| [DVP-18](https://github.com/Concord-API/API-5/issues/264) Export metrics with OpenTelemetry only when an OTLP endpoint is configured | `thiagosabreu` | [#95](https://github.com/Concord-API/API5-Backend/pull/95) |
| [DVP-19](https://github.com/Concord-API/API-5/issues/265) Expose warehouse availability and last-extraction age as metrics | `thiagosabreu` | [#114](https://github.com/Concord-API/API5-Backend/pull/114) |
| [DVP-20](https://github.com/Concord-API/API-5/issues/266) Count searches with no result without recording the query text | `thiagosabreu` | [#116](https://github.com/Concord-API/API5-Backend/pull/116) |
| [DVP-21](https://github.com/Concord-API/API-5/issues/267) Send the API logs over OTLP when configured | `thiagosabreu` | [#113](https://github.com/Concord-API/API5-Backend/pull/113) |
| [DVP-22](https://github.com/Concord-API/API-5/issues/268) Test the metrics and logs contract | `thiagosabreu` | [#118](https://github.com/Concord-API/API5-Backend/pull/118) |
| [DVP-23](https://github.com/Concord-API/API-5/issues/269) Write the WinSW definitions and the Windows configuration for Prometheus and Loki | `thiagosabreu` | [#97](https://github.com/Concord-API/API5-Backend/pull/97) |
| [DVP-24](https://github.com/Concord-API/API-5/issues/270) Write the install script for Alloy, Prometheus, Loki and Grafana | `thiagosabreu` | [#123](https://github.com/Concord-API/API5-Backend/pull/123) |
| [DVP-25](https://github.com/Concord-API/API-5/issues/271) Prepare the client's Postgres with pg_stat_statements and a monitoring user | `thiagosabreu` | [#126](https://github.com/Concord-API/API5-Backend/pull/126) |
| [DVP-26](https://github.com/Concord-API/API-5/issues/272) Collect Windows, IIS, service and Postgres metrics in Alloy | `thiagosabreu` | [#143](https://github.com/Concord-API/API5-Backend/pull/143) |
| [DVP-27](https://github.com/Concord-API/API-5/issues/273) Probe /health and /health/ready every minute from Alloy | `thiagosabreu` | [#139](https://github.com/Concord-API/API5-Backend/pull/139) |
| [DVP-28](https://github.com/Concord-API/API-5/issues/274) Configure Grafana for offline use with a single admin account | `thiagosabreu` | [#140](https://github.com/Concord-API/API5-Backend/pull/140) |
| [DVP-29](https://github.com/Concord-API/API-5/issues/275) Provision the Prometheus and Loki data sources | `thiagosabreu` | [#141](https://github.com/Concord-API/API5-Backend/pull/141) |
| [DVP-30](https://github.com/Concord-API/API-5/issues/276) Provision the overview, API, data, database and server dashboards as code | `thiagosabreu` | [#146](https://github.com/Concord-API/API5-Backend/pull/146) |
| [DVP-31](https://github.com/Concord-API/API-5/issues/277) Validate the Alloy and Prometheus configuration in CI | `thiagosabreu` | [#142](https://github.com/Concord-API/API5-Backend/pull/142) |
| [DVP-40](https://github.com/Concord-API/API-5/issues/293) Send the API logs only to the file and OTLP, and read the warehouse metrics after the migration | `thiagosabreu` | [#119](https://github.com/Concord-API/API5-Backend/pull/119) and [#147](https://github.com/Concord-API/API5-Backend/pull/147) |
| [DVP-42](https://github.com/Concord-API/API-5/issues/309) Export traces with OpenTelemetry when configured | `thiagosabreu` | [#158](https://github.com/Concord-API/API5-Backend/pull/158) |
| [DVP-43](https://github.com/Concord-API/API-5/issues/310) Instrument Npgsql and drop the health endpoints from traces | `thiagosabreu` | [#160](https://github.com/Concord-API/API5-Backend/pull/160) |
| [DVP-44](https://github.com/Concord-API/API-5/issues/311) Add the span id to the file log | `thiagosabreu` | [#162](https://github.com/Concord-API/API5-Backend/pull/162) |
| [DVP-45](https://github.com/Concord-API/API-5/issues/312) Test the traces contract | `thiagosabreu` | [#163](https://github.com/Concord-API/API5-Backend/pull/163) |
| [DVP-46](https://github.com/Concord-API/API-5/issues/313) Add Tempo to the installation: WinSW, configuration and script | `thiagosabreu` | [#159](https://github.com/Concord-API/API5-Backend/pull/159) |
| [DVP-47](https://github.com/Concord-API/API-5/issues/314) Provision the Tempo data source with trace-to-log correlation | `thiagosabreu` | [#164](https://github.com/Concord-API/API5-Backend/pull/164) |
| [DVP-51](https://github.com/Concord-API/API-5/issues/318) Publish Grafana under /monitoramento/ through the reverse proxy | `thiagosabreu` | [#183](https://github.com/Concord-API/API5-Backend/pull/183) |
| [DVP-52](https://github.com/Concord-API/API-5/issues/319) Run Alloy, Prometheus, Loki, Tempo and Grafana on the homologation environment | `thiagosabreu` | no PR: it is the install on the VM |
| [DVP-53](https://github.com/Concord-API/API-5/issues/320) Collect homologation Postgres metrics with pg_stat_statements through a monitor-only role | `thiagosabreu` | no PR: it is the install on the VM |
| [DVP-60](https://github.com/Concord-API/API-5/issues/371) Send the k6 results to Prometheus and show them on a Grafana dashboard | `thiagosabreu` | [#185](https://github.com/Concord-API/API5-Backend/pull/185) |
| [DVP-75](https://github.com/Concord-API/API-5/issues/404) Cache the search filter options until the next load | `thiagosabreu` | [#187](https://github.com/Concord-API/API5-Backend/pull/187) |
| [DVP-76](https://github.com/Concord-API/API-5/issues/405) Expand the search synonyms once per search | `thiagosabreu` | [#188](https://github.com/Concord-API/API5-Backend/pull/188) |
| [DVP-77](https://github.com/Concord-API/API-5/issues/406) Bound the database connection pool and stop answering 500 when it times out | `thiagosabreu` | [#189](https://github.com/Concord-API/API5-Backend/pull/189) |
| [DVP-78](https://github.com/Concord-API/API-5/issues/407) Extend the API latency histogram beyond 10 s | `thiagosabreu` | [#190](https://github.com/Concord-API/API5-Backend/pull/190) |

**Tools and versions:**

- [Prometheus 3.15.0](https://github.com/prometheus/prometheus/releases/tag/v3.15.0).
- [Loki 3.7.8](https://github.com/grafana/loki/releases/tag/v3.7.8).
- [Tempo 3.1.1](https://github.com/grafana/tempo/releases/tag/v3.1.1).
- [Alloy 1.20.1](https://github.com/grafana/alloy/releases/tag/v1.20.1).
- [Grafana 13.2.3](https://grafana.com/docs/grafana/latest/), MSI from `dl.grafana.com` (see
  `artifacts.json`).
- [WinSW 2.12.0](https://github.com/winsw/winsw/releases/tag/v2.12.0).
- [OpenTelemetry .NET](https://github.com/open-telemetry/opentelemetry-dotnet):
  `OpenTelemetry.Extensions.Hosting` 1.19.1, `OpenTelemetry.Exporter.OpenTelemetryProtocol` 1.19.1
  and `OpenTelemetry.Instrumentation.AspNetCore` 1.19.0.
- Serilog: `Serilog.AspNetCore` 9.0.0 and `Serilog.Sinks.File` 6.0.0. Npgsql 9.0.3.
- [k6 2.3.0](https://github.com/grafana/k6/releases/tag/v2.3.0), used in the homologation test.
- Pester 5.7.1 and PSScriptAnalyzer 1.24.0, used in the `Observability` workflow.

**Docs of the other fronts:** [Deploy](../deploy/README.md), which installs the stack at the client,
and [CI](../ci/README.md), which owns `Acceptance` and the k6 inside it.
