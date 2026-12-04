# Monitoramento

A frente de Monitoramento mostra como o Ratio está no servidor do cliente: se a API está no ar, se
o dado está carregado, quanto cada rota demora, os erros, os logs, os traces, o servidor e o
banco. A API exporta a telemetria por OpenTelemetry, e uma stack aberta, instalada no próprio
servidor, guarda e mostra tudo no Grafana. O dado não sai do cliente.

Veja a versão em inglês [aqui](../../../DevOps/monitoring/README.md).

| | |
| --- | --- |
| Construída por | `thiagosabreu` |
| Repositórios | [API5-Backend](https://github.com/Concord-API/API5-Backend): telemetria da API em [`Ratio/Ratio.Api/Observability/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Api/Observability), stack em [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) e teste de carga em [`acceptance/k6/`](https://github.com/Concord-API/API5-Backend/tree/main/acceptance/k6) |
| Tasks | [DVP-18](https://github.com/Concord-API/API-5/issues/264) a [DVP-31](https://github.com/Concord-API/API-5/issues/277), [DVP-40](https://github.com/Concord-API/API-5/issues/293), [DVP-42](https://github.com/Concord-API/API-5/issues/309) a [DVP-47](https://github.com/Concord-API/API-5/issues/314), [DVP-51](https://github.com/Concord-API/API-5/issues/318) a [DVP-53](https://github.com/Concord-API/API-5/issues/320), [DVP-60](https://github.com/Concord-API/API-5/issues/371), [DVP-75](https://github.com/Concord-API/API-5/issues/404) a [DVP-78](https://github.com/Concord-API/API-5/issues/407) (lista completa em [Referências](#referências)) |
| Atualizada em | 03/12/2026 |

## Visão geral

A frente faz quatro coisas:

1. **Telemetria na API:** a API (`service.name` = `ratio-api`) exporta métricas, logs e traces por
   OpenTelemetry, só quando o `OpenTelemetry:Endpoint` está configurado.
2. **Stack no servidor:** o Alloy recebe a telemetria da API e coleta o Windows, o IIS, os serviços,
   o PostgreSQL e as sondas de `/health`. O Prometheus guarda as métricas, o Loki os logs e o Tempo
   os traces.
3. **Dashboards:** o Grafana mostra seis dashboards, versionados como código, publicado em
   `/monitoramento/` pelo IIS.
4. **Teste de carga na homologação:** o k6 roda de uma máquina do time contra a homologação e manda
   o resultado para o Prometheus, onde aparece no painel "Ratio · Carga".

Onde a frente entra no processo:

1. O código de telemetria da API vai dentro do zip da release (`ratio-api-<tag>-win-x64.zip`), como
   o resto da API ([release do Backend](../ci/README.md#release-do-backend-e-do-frontend)).
2. A pasta `observability/` **não** vai na release (a DVP-54 foi cancelada). Os scripts dela instalam
   a stack no servidor.
3. Quando e em que ordem instalar no cliente é da frente de [Deploy](../deploy/README.md), na
   [DVP-68](https://github.com/Concord-API/API-5/issues/380), ainda aberta.

Do que a frente depende:

- **API:** o `OpenTelemetry:Endpoint` (variável `OpenTelemetry__Endpoint`) apontando para o Alloy
  local.
- **PostgreSQL do cliente:** a extensão `pg_stat_statements` e o papel `ratio_monitor`, criados pelo
  `Initialize-PostgresMonitoring.ps1`.
- **IIS do servidor:** URL Rewrite e ARR com o proxy ligado, `preserveHostHeader`, a feature
  WebSocket e uma regra global para `/monitoramento/` (ver
  [Configurar o IIS para o Grafana](#configurar-o-iis-para-o-grafana)).
- **Windows Server:** com as atualizações cumulativas em dia (ver
  [Problemas conhecidos](#problemas-conhecidos)).

Com quem conversa:

- **[CI](../ci/README.md) (`victorgsnogueira`):** o workflow `Observability` roda nos PRs do
  Backend. O k6 dentro do `Acceptance` é da CI; o mesmo `load.ts` roda aqui contra a homologação.
- **[Deploy](../deploy/README.md) (`IsaacOliveiraSouza`):** instala a stack no servidor do cliente,
  depois do primeiro deploy.

O que quebra se a frente parar:

- **A aplicação não quebra.** Sem o `OpenTelemetry:Endpoint`, a API não exporta nada e funciona
  igual. Com o endpoint configurado e o Alloy parado, a API continua respondendo e só a telemetria
  se perde.
- Perde-se a visão de disponibilidade (`/health` e `/health/ready`), a latência e os erros por rota,
  os logs centralizados, os traces, as métricas do servidor e do banco e o painel do teste de carga.
- O log em arquivo da API continua, em `C:\ProgramData\Ratio\logs\`.

## O que existe

### Componentes da stack

As versões vêm do
[`observability/artifacts.json`](https://github.com/Concord-API/API5-Backend/blob/main/observability/artifacts.json).

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| Prometheus `3.15.0` | serviço `ratio-prometheus` (WinSW), em `C:\Program Files\Ratio\observability\prometheus` | guarda as métricas; recebe por remote write |
| Loki `3.7.8` | serviço `ratio-loki` (WinSW), em `C:\Program Files\Ratio\observability\loki` | guarda os logs; recebe por OTLP em `/otlp` |
| Tempo `3.1.1` | serviço `ratio-tempo` (WinSW), em `C:\Program Files\Ratio\observability\tempo` | guarda os traces |
| WinSW `2.12.0` | copiado como `ratio-<componente>.exe` em cada pasta | roda o Prometheus, o Loki e o Tempo como serviço do Windows |
| Alloy `1.20.1` | serviço `Alloy` (instalador oficial, conta LocalSystem) | coletor: recebe o OTLP da API e coleta Windows, IIS, serviços, PostgreSQL e as sondas de health |
| Grafana `13.2.3` | serviço `Grafana` (MSI oficial), em `C:\Program Files\GrafanaLabs\grafana` | dashboards |

### Scripts

Todos em Windows PowerShell 5.1, salvos em UTF-8 com BOM.

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `Get-ObservabilityArtifacts.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | baixa os 6 artefatos do `artifacts.json` e confere o SHA256. Parâmetro: `-Destination` |
| `Install-Observability.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | instala ou atualiza a stack. Exige administrador. Parâmetro: `-ArtifactsPath` |
| `Initialize-PostgresMonitoring.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | liga o `pg_stat_statements`, cria o papel `ratio_monitor` e grava o DSN no serviço do Alloy. Exige administrador. Obrigatórios: `-PostgresBin` e `-PostgresService`; opcionais: `-PostgresHost` (`127.0.0.1`), `-Port` (`5432`), `-Database` (`ratio`) e `-AdminUser` (`postgres`) |
| `Reset-GrafanaAdminPassword.ps1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | troca a senha do `admin` do Grafana. Exige administrador |
| `Observability.psm1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | funções dos scripts: manifesto, hash, WinSW, permissão, instaladores, senha do Grafana e variáveis de ambiente de serviço |
| `artifacts.json` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | manifesto: nome, versão, arquivo, URL e SHA256 de cada artefato |
| `PSScriptAnalyzerSettings.psd1` | [`observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability) | regras do analisador, com a compatibilidade com o 5.1 |
| `Observability.Tests.ps1` | [`observability/tests/`](https://github.com/Concord-API/API5-Backend/tree/main/observability/tests) | testes Pester dos scripts, das configurações e dos dashboards |
| `Test-ObservabilityConfig.ps1` | [`observability/tests/`](https://github.com/Concord-API/API5-Backend/tree/main/observability/tests) | valida as configurações com os binários reais: `promtool check config`, `loki -verify-config`, `tempo -config.verify=true` e `alloy validate` |
| `Invoke-LoadTest.ps1` | [`acceptance/k6/`](https://github.com/Concord-API/API5-Backend/tree/main/acceptance/k6) | roda o k6 contra a homologação e manda o resultado ao Prometheus. Parâmetros: `-BaseUrl` (obrigatório), `-K6Path` e `-ScriptPath` |
| `load.ts` | [`acceptance/k6/`](https://github.com/Concord-API/API5-Backend/tree/main/acceptance/k6) | roteiro do k6: busca, detalhe do tema e painéis. 30 s subindo até 100 usuários, 1 min em 100 e 15 s descendo. Limites: `p(95)<500` ms, falhas abaixo de 1% e checks acima de 99% |

### Configurações

| Item | Onde fica no servidor | Para que serve |
| --- | --- | --- |
| [`alloy/config.alloy`](https://github.com/Concord-API/API5-Backend/blob/main/observability/alloy/config.alloy) | `C:\ProgramData\Ratio\observability\alloy\config.alloy` | o caminho dos dados no Alloy (ver [Como funciona](#como-funciona)) |
| [`prometheus/prometheus.yml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/prometheus/prometheus.yml) | `C:\Program Files\Ratio\observability\prometheus` | só o scrape do próprio Prometheus; o resto chega por remote write do Alloy |
| [`prometheus/ratio-prometheus.xml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/prometheus/ratio-prometheus.xml) | idem | definição WinSW: `--storage.tsdb.retention.time=30d`, `--web.listen-address=127.0.0.1:9090` e `--web.enable-remote-write-receiver` |
| [`loki/loki.yml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/loki/loki.yml) | `C:\Program Files\Ratio\observability\loki` | `retention_period: 360h`, compactor com retenção ligada, schema `v13` `tsdb` e sem envio de estatística |
| [`loki/ratio-loki.xml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/loki/ratio-loki.xml) | idem | definição WinSW, com `LOKI_DATA_DIR` |
| [`tempo/tempo.yml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/tempo/tempo.yml) | `C:\Program Files\Ratio\observability\tempo` | recebe OTLP gRPC em `127.0.0.1:4417`, `block_retention: 360h`, armazenamento local e sem envio de estatística |
| [`tempo/ratio-tempo.xml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/tempo/ratio-tempo.xml) | idem | definição WinSW, com `TEMPO_DATA_DIR` |
| [`grafana/custom.ini`](https://github.com/Concord-API/API5-Backend/blob/main/observability/grafana/custom.ini) | `C:\Program Files\GrafanaLabs\grafana\conf\custom.ini` | `127.0.0.1:3000`, `root_url` em `/monitoramento/` com `serve_from_sub_path`; offline (sem relatório de uso, checagem de atualização, feed de notícias, plugins, snapshots externos, gravatar e dashboards públicos); uma conta só (sem cadastro, sem anônimo, `password_policy = true`); página inicial `visao-geral.json` |
| [`grafana/provisioning/datasources/ratio.yaml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/grafana/provisioning/datasources/ratio.yaml) | `...\grafana\conf\provisioning\datasources` | fontes `Prometheus` (uid `prometheus`, padrão, `timeInterval: 60s`), `Loki` (uid `loki`, campo derivado `TraceID` → Tempo) e `Tempo` (uid `tempo`, `tracesToLogsV2` → Loki), todas `editable: false` |
| [`grafana/provisioning/dashboards/ratio.yaml`](https://github.com/Concord-API/API5-Backend/blob/main/observability/grafana/provisioning/dashboards/ratio.yaml) | `...\grafana\conf\provisioning\dashboards` | provedor `ratio`: pasta `Ratio`, `disableDeletion: true`, `allowUiUpdates: false`, relê a cada 60 s a pasta `C:\ProgramData\Ratio\observability\grafana\dashboards` |
| [`postgres/monitor.sql`](https://github.com/Concord-API/API5-Backend/blob/main/observability/postgres/monitor.sql) | executado pelo `Initialize-PostgresMonitoring.ps1` | `CREATE EXTENSION pg_stat_statements` e o papel `ratio_monitor` (`LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 5`, membro de `pg_monitor`, com `CONNECT` no banco) |
| [`.github/workflows/observability.yml`](https://github.com/Concord-API/API5-Backend/blob/main/.github/workflows/observability.yml) | GitHub Actions, `windows-2025`, job `Observability checks` | roda em PR para `main` e `us*` e em push na `main`, quando muda `observability/**` ou o próprio workflow |

### Dashboards

Ficam em
[`observability/grafana/dashboards/`](https://github.com/Concord-API/API5-Backend/tree/main/observability/grafana/dashboards)
e aparecem na pasta "Ratio" do Grafana.

| Arquivo | Título e uid | O que mostra |
| --- | --- | --- |
| `visao-geral.json` | "Ratio · Visão geral", `ratio-visao-geral` (página inicial) | API no ar e dado pronto (sondas), estado do DW, idade da última carga, requisições por minuto, P95, tráfego por status, tempo de resposta, erros 5xx e "Alertas ativos" (vazio: não há regra de alerta) |
| `api.json` | "Ratio · API", `ratio-api` | por rota: requisições, P95 e erros por status; processo .NET (memória, coletas de lixo, threads do pool); traces "Requisições acima de 1 s" e "Requisições com erro"; logs `{service_name="ratio-api"}` |
| `dados.json` | "Ratio · Dados", `ratio-dados` | estado do DW ao longo do tempo, idade da última carga e buscas sem resultado |
| `banco.json` | "Ratio · Banco", `ratio-banco` | banco no ar, conexões, tamanho, acerto do cache, transações, locks e as 10 consultas com mais tempo acumulado (`pg_stat_statements`) |
| `servidor.json` | "Ratio · Servidor", `ratio-servidor` | CPU, memória, tempo ligado, disco, rede, conexões e requisições do IIS por site e o estado dos serviços |
| `carga.json` | "Ratio · Carga", `ratio-carga` | por execução do k6 (`testid`): usuários virtuais, req/s, P95 e falhas do k6, com a API e o banco no mesmo intervalo. Em produção fica vazio |

### Métricas

| Métrica | De onde vem | O que mede |
| --- | --- | --- |
| `ratio_warehouse_availability` | API, meter `Ratio.Api` (`ratio.warehouse.availability`) | um ponto por `state` (`ready`, `empty`, `unavailable`); vale 1 no estado atual. Relida a cada 60 s pelo `WarehouseMetricsService` |
| `ratio_warehouse_last_extraction_age_seconds` | API, meter `Ratio.Api` (`ratio.warehouse.last_extraction.age`) | segundos desde o `MAX(extracted_at)` de `dw.fact_case_event`. Só existe no estado `ready`. Relida a cada 60 s |
| `ratio_search_empty_results_total` | API, meter `Ratio.Api` (`ratio.search.empty_results`) | buscas sem tema, sem nenhum atributo: o texto buscado nunca é gravado |
| `http_server_request_duration_seconds` e as métricas do Kestrel e do runtime | API, meters `Microsoft.AspNetCore.Hosting`, `Microsoft.AspNetCore.Server.Kestrel` e `System.Runtime` | latência e volume por rota, conexões e processo. O histograma vai até 60 s (DVP-78) |
| `probe_success`, `probe_http_status_code` e `probe_duration_seconds` | Alloy, `job="integrations/blackbox/live"` (`/health`) e `job="integrations/blackbox/ready"` (`/health/ready`) | disponibilidade da API e do dado |
| `windows_*` | Alloy, coletores `cpu`, `logical_disk`, `memory`, `net`, `os`, `service`, `system` e `iis` | servidor, IIS e serviços. Os serviços são filtrados pela regex `ratio-.*`, `postgresql.*`, `Alloy`, `Grafana`, `W3SVC` e `WAS` |
| `pg_*`, inclusive `pg_up` e `pg_stat_statements_*` | Alloy, com `include_query = true`, `limit = 50` e `query_length = 200` | banco. O texto da consulta vem normalizado pelo PostgreSQL, com `$1`, `$2` |

### Portas, pastas e URLs

Tudo escuta só em `127.0.0.1`:

| Porta | Uso |
| --- | --- |
| 4317 | Alloy, OTLP gRPC: entrada da API |
| 12345 | Alloy: interface e `/-/ready` |
| 9090 | Prometheus |
| 3100 e 9096 | Loki, HTTP e gRPC |
| 3200 e 9097 | Tempo, HTTP e gRPC |
| 4417 | Tempo, OTLP gRPC: entrada do Alloy |
| 3000 | Grafana |
| 5432 | PostgreSQL |

A API escuta nas portas 5001 e 5002, uma por slot (ver a doc de [Deploy](../deploy/README.md)).
As sondas do Alloy ainda apontam para a porta 5000 (ver [Problemas conhecidos](#problemas-conhecidos)).

| Pasta | O que guarda | Retenção |
| --- | --- | --- |
| `C:\ProgramData\Ratio\observability\prometheus\data` | dados do Prometheus | 30 dias |
| `C:\ProgramData\Ratio\observability\loki\data` (`chunks`, `rules`, `compactor`) | dados do Loki | 15 dias |
| `C:\ProgramData\Ratio\observability\tempo\data` (`wal`, `blocks`) | dados do Tempo | 15 dias |
| `C:\Program Files\GrafanaLabs\grafana\data\grafana.db` | usuários e preferências do Grafana | não se aplica |
| `C:\ProgramData\Ratio\observability\<prometheus\|loki\|tempo>\logs` | logs do WinSW | 8 arquivos de 10 MB |
| `C:\ProgramData\Ratio\observability\grafana\dashboards` | os `.json` dos dashboards | não se aplica |
| `C:\ProgramData\GrafanaLabs\Alloy\data` | dados do Alloy, criados pelo instalador | não está no código: foi visto no serviço da homologação |

URLs:

- Grafana: `http://<servidor>/monitoramento/` pelo IIS; no próprio servidor,
  `http://127.0.0.1:3000/monitoramento/`.
- Prontidão: `http://127.0.0.1:9090/-/ready`, `http://127.0.0.1:3100/ready`,
  `http://127.0.0.1:3200/ready`, `http://127.0.0.1:12345/-/ready` e
  `http://127.0.0.1:3000/api/health`.

### Homologação

O ambiente do cliente é simulado em VMs, só para testes. O Deploy e o Monitoramento têm uma cada: a
do monitoramento é separada da VM `ratio-ws` do [Deploy](../deploy/README.md).

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| VM do monitoramento | criada por `thiagosabreu`, fora de repositório | Windows Server 2022 de avaliação, com 4 vCPU e 8 GB, onde a stack foi instalada e validada (DVP-52 e DVP-53) e contra a qual roda o teste de carga. Nela, a API roda como serviço `ratio-api`, na porta 5000 |

### Credenciais e variáveis

Só o nome e onde fica: nenhum valor está no repositório.

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `OpenTelemetry:Endpoint` / `OpenTelemetry__Endpoint` | variável de ambiente dos serviços da API (ver [Deploy](../deploy/README.md)) | liga a exportação; valor esperado: o Alloy local, `http://127.0.0.1:4317` |
| `RATIO_MONITOR_DSN` | `Environment` do serviço `Alloy`, em `HKLM\SYSTEM\CurrentControlSet\Services\Alloy` | DSN do `ratio_monitor`. Sem ele, o Alloy usa um DSN reserva sem senha, e o `pg_up` fica 0 |
| Senha do `ratio_monitor` | gerada pelo `Initialize-PostgresMonitoring.ps1`, com 32 caracteres aleatórios | só existe dentro do `RATIO_MONITOR_DSN` |
| Senha do `admin` do Grafana | digitada por quem instala, na primeira instalação ou no `Reset-GrafanaAdminPassword.ps1` | política: 12 caracteres, com maiúscula, minúscula, número e símbolo. Fica com o cliente |
| Senha do `postgres` | pedida pelo `Initialize-PostgresMonitoring.ps1` | não é gravada |
| `LOKI_DATA_DIR` e `TEMPO_DATA_DIR` | XML do WinSW | pastas de dados |
| `K6_PROMETHEUS_RW_SERVER_URL` e `K6_PROMETHEUS_RW_TREND_STATS` | definidas pelo `Invoke-LoadTest.ps1` na execução | para onde o k6 manda o resultado e quais estatísticas |

## Como funciona

### Gatilhos

- A coleta roda sozinha: os serviços sobem com o Windows e o Alloy coleta a cada 1 min.
- A API exporta quando sobe com o `OpenTelemetry:Endpoint` configurado.
- O teste de carga roda à mão, de uma máquina do time, contra a homologação.

### Caminho dos dados

1. A API manda métricas, logs e traces por OTLP gRPC para o Alloy, em `127.0.0.1:4317`.
2. O Alloy agrupa em lote (`otelcol.processor.batch`) e manda:
   - as métricas, convertidas pelo `otelcol.exporter.prometheus`, para o Prometheus, por remote
     write (`/api/v1/write`);
   - os logs para o Loki, em `http://127.0.0.1:3100/otlp`;
   - os traces para o Tempo, em `127.0.0.1:4417`.
3. A cada 1 min, o Alloy coleta os exportadores embutidos e manda ao Prometheus por remote write:
   - `blackbox`: `/health` e `/health/ready`, com timeout de 5 s;
   - `windows`;
   - `postgres`, com o `RATIO_MONITOR_DSN`.
4. O Grafana consulta o Prometheus, o Loki e o Tempo. O IIS repassa `/monitoramento/` para
   `127.0.0.1:3000`.
5. No teste de carga, o k6 manda o resultado (`experimental-prometheus-rw`) para
   `<homologação>/k6-metricas`. Só na homologação, o IIS repassa para o Prometheus os `POST` vindos
   dos IPs permitidos. O resultado aparece em "Ratio · Carga", com `testid` = data e hora da
   execução.

```mermaid
flowchart TD
    API["API ratio-api"] -->|"OTLP gRPC :4317<br/>métricas, logs e traces"| ALLOY["Alloy"]
    ALLOY -->|"remote write"| PROM["Prometheus :9090<br/>30 dias"]
    ALLOY -->|"OTLP HTTP /otlp"| LOKI["Loki :3100<br/>15 dias"]
    ALLOY -->|"OTLP gRPC :4417"| TEMPO["Tempo :3200<br/>15 dias"]
    ALLOY -.->|"a cada 1 min"| COLETA["Sondas de /health,<br/>Windows, IIS, serviços<br/>e PostgreSQL"]
    GRAF["Grafana :3000"] --> PROM
    GRAF --> LOKI
    GRAF --> TEMPO
    USER["Usuário na rede do cliente"] -->|"/monitoramento/"| IIS["IIS"]
    IIS --> GRAF
    K6["k6, máquina do time"] -->|"/k6-metricas<br/>só na homologação"| IIS
    IIS -.->|"POST /api/v1/write"| PROM
```

### Na API

- **Sem endpoint:** o `AddRatioObservability` só registra o `SearchMetrics` e não liga nenhum
  exportador.
- **Métricas:** meters `Microsoft.AspNetCore.Hosting`, `Microsoft.AspNetCore.Server.Kestrel`,
  `System.Runtime` e `Ratio.Api`, com buckets explícitos no `http.server.request.duration`, de
  0,005 s a 60 s.
- **Traces:**
  - `ParentBasedSampler(RequestRootSampler)`: só um span de servidor HTTP começa um trace;
  - `AddAspNetCoreInstrumentation` sem as rotas `/health*`;
  - `AddSource("Npgsql")`: cada comando do banco aparece como filho da requisição;
  - o `url.query` chega ao Tempo como `?q=Redacted`.
- **Logs:** Serilog com `ReadFrom.Configuration` e `writeToProviders: true`. O `ClearProviders`
  tira o Event Log do Windows. O OTLP usa `IncludeFormattedMessage = true`, e o arquivo tem
  `{TraceId} {SpanId}` no `outputTemplate` do `appsettings.json`.
- **Contrato fixado por teste:** o
  [`TelemetryContractTests.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api.Tests/Observability/TelemetryContractTests.cs)
  cobre os nomes, as unidades e os atributos das métricas, o `service.name`, os spans e o texto da
  busca fora de métricas, logs e spans.

### Dashboards

O `Install-Observability.ps1` copia os `.json` para o servidor. O Grafana relê a pasta a cada 60 s, e
uma mudança feita pela tela não é salva (`allowUiUpdates: false`).

## Decisões

### OpenTelemetry na API e uma stack aberta no servidor do cliente

- **Contexto:** o servidor é um Windows na rede do cliente.
- **Alternativas:** não registradas.
- **Por quê:** ferramentas abertas, sem licença e sem nuvem; o dado não sai do cliente.
- **Consequências:** o time mantém seis componentes, com versão fixa.

### A pasta `observability/` dentro do API5-Backend

- **Contexto:** onde guardar os scripts e as configurações.
- **Alternativas:** um repositório novo.
- **Por quê:** versiona junto com a API, que define as métricas que os dashboards usam.
- **Consequências:** o workflow `Observability` roda no Backend.

### Versões fixas, com SHA256, no `artifacts.json`

- **Contexto:** a instalação precisa ser repetível e funcionar sem internet no servidor.
- **Alternativas:** baixar a última versão na instalação.
- **Por quê:** dá para conferir cada arquivo e instalar offline. A regra é usar a versão com cerca
  de um mês de uso.
- **Consequências:** atualizar é editar o manifesto. O WinSW não publica checksum: o SHA256 dele foi
  calculado do download oficial.

### Tudo escuta só em `127.0.0.1`

- **Contexto:** segurança, num servidor único.
- **Alternativas:** o Grafana em `0.0.0.0` com firewall; um site do IIS próprio, em outra porta.
- **Por quê:** o único acesso de fora é o Grafana, pelo IIS.
- **Consequências:** o k6 precisa da regra `/k6-metricas` no IIS da homologação.

### Telemetria só com o `OpenTelemetry:Endpoint` configurado (DVP-18)

- **Contexto:** a aplicação não pode depender do monitoramento.
- **Alternativas:** a exportação sempre ligada.
- **Por quê:** a API roda igual sem a stack.
- **Consequências:** sem a variável, os dashboards da API ficam vazios.

### Prometheus, Loki e Tempo pelo WinSW, como `NT AUTHORITY\LocalService`

- **Contexto:** os três não têm instalador de serviço para Windows.
- **Alternativas:** não registradas.
- **Por quê:** o WinSW reinicia o serviço sozinho e roda os logs.
- **Consequências:** a permissão de escrita usa o SID `S-1-5-19`, que não depende do idioma do
  Windows. O Alloy e o Grafana usam os instaladores oficiais, e o Alloy roda como LocalSystem,
  porque a coleta do Windows precisa disso.

### Configuração do Alloy em `C:\ProgramData\Ratio\observability\alloy\`

- **Contexto:** o instalador do Alloy aceita `/CONFIG=`.
- **Alternativas:** não registradas.
- **Por quê:** o caminho não tem espaço.
- **Consequências:** o script copia a configuração antes de rodar o instalador.

### Grafana offline, com uma conta `admin` só (DVP-28)

- **Contexto:** o servidor do cliente não tem internet garantida.
- **Alternativas:** a configuração padrão, que gera cerca de 20 erros de rede na subida.
- **Por quê:** sobe sem erro e sem conta extra.
- **Consequências:** a senha é definida na primeira instalação e trocada pelo
  `Reset-GrafanaAdminPassword.ps1`.

### Grafana em `/monitoramento/` pelo IIS (DVP-51)

- **Contexto:** o cliente acessa pela mesma porta da aplicação.
- **Alternativas:** um site do IIS só do Grafana, em outra porta; o Grafana direto na rede.
- **Por quê:** uma porta só, HTTPS e restrição de acesso num lugar só, e o Grafana continua em
  `127.0.0.1`.
- **Consequências:** `root_url` e `serve_from_sub_path` no `custom.ini`; o IIS precisa de uma regra
  global, de `preserveHostHeader` e de WebSocket.

### A stack não configura o IIS

- **Contexto:** o IIS do servidor é do cliente (confirmado por `thiagosabreu` em 19/11/2026).
- **Alternativas:** um script de IIS na pasta `observability/`.
- **Por quê:** quem prepara o IIS no servidor é o instalador do [Deploy](../deploy/README.md), que a
  TI do cliente roda.
- **Consequências:** esta frente entrega os requisitos do IIS para o Grafana (ver
  [Configurar o IIS para o Grafana](#configurar-o-iis-para-o-grafana)); o instalador do Deploy
  ainda não cobre todos (DVP-68).

### O texto buscado nunca é gravado (LGPD)

- **Contexto:** a busca pode ter dado pessoal.
- **Alternativas:** não se aplica.
- **Por quê:** privacidade.
- **Consequências:** o `ratio.search.empty_results` não tem atributo, o `url.query` é redigido, o
  `pg_stat_statements` traz as consultas normalizadas e os testes de contrato fixam isso.

### Traces só de requisições HTTP, sem `/health` (DVP-43)

- **Contexto:** as sondas rodam a cada minuto.
- **Alternativas:** não registradas.
- **Por quê:** não encher o Tempo com sondas.
- **Consequências:** não existe trace de trabalho em segundo plano, como a migração e a leitura das
  métricas do DW.

### Logs só no arquivo e no OTLP, fora do Event Log (DVP-40)

- **Contexto:** como serviço do Windows, cada requisição ia para o Event Log.
- **Alternativas:** não registradas.
- **Por quê:** o Event Log não é lugar de log de requisição.
- **Consequências:** uma mudança no logging precisa ser testada com a API rodando como serviço.

### Dashboards como código, sem edição pela tela

- **Contexto:** a homologação e a produção precisam ter os mesmos painéis.
- **Alternativas:** não registradas.
- **Por quê:** a fonte é o repositório.
- **Consequências:** uma mudança feita pela tela se perde.

### `timeInterval: 60s` na fonte Prometheus

- **Contexto:** a coleta e a exportação acontecem a cada 1 min.
- **Alternativas:** não registradas.
- **Por quê:** o `$__rate_interval` fica correto.
- **Consequências:** um teste de carga curto aparece com poucos pontos.

### Retenção de 30 dias no Prometheus e de 15 no Loki e no Tempo

- **Contexto:** o espaço em disco do servidor do cliente.
- **Alternativas:** não registradas.
- **Por quê:** o motivo dos números não foi registrado, e a medição de disco foi cancelada
  (DVP-55).
- **Consequências:** o dimensionamento do disco não foi medido (ver [Para continuar](#para-continuar)).

### O k6 nunca roda em produção, e a homologação só tem o que sai na release (DVP-60)

- **Contexto:** medir o desempenho sem alterar a produção.
- **Alternativas:** o k6 dentro do servidor; o `load.ts` dentro de `observability/`; o pacote de
  monitoramento na release; uma tarefa agendada; um runner do GitHub.
- **Por quê:** a homologação não guarda clone do repositório, e o k6 só chega nela pelo IIS.
- **Consequências:** o k6 roda de uma máquina do time, com o clone; só a homologação tem a regra
  `/k6-metricas`; o `Invoke-LoadTest.ps1` não tem teste nem passo de CI.

### Correções que vieram do teste de carga (DVP-75 a DVP-78)

- **Contexto:** com 100 usuários, aconteceu uma cadeia: consultas lentas a cada busca, conexões
  presas, o pool cresceu até 76 conexões, a CPU foi a 100%, `TimeoutException` ao abrir conexão e
  resposta 500.
- **Alternativas:** não registradas.
- **Por quê:** cada correção ataca um elo da cadeia:
  - DVP-75: guardar as opções de filtro da busca até a próxima carga (`CachedCourtLevelReader`,
    `CachedCourtCaseCountReader` e `PublishedLoadVersion`, que confere a versão da carga a cada
    60 s);
  - DVP-76: expandir os sinônimos uma vez por busca (migration
    `V027__expand_search_query_once.sql`);
  - DVP-77: `Maximum Pool Size` padrão 40, e o `DatabaseUnavailableHandler` responde 503 com
    `Retry-After: 5` para uma `NpgsqlException` transitória;
  - DVP-78: buckets do histograma até 60 s; antes, o P95 travava em 10 s.
- **Consequências:** medido antes e depois na homologação (ver
  [Rodar o teste de carga contra a homologação](#rodar-o-teste-de-carga-contra-a-homologação)).

## Como fazer

### Instalar a stack num servidor novo

**Quando:** depois do primeiro deploy da API. No cliente, quem roda é a TI, na ordem da doc de
[Deploy](../deploy/README.md).

**Antes de começar:**

- Windows Server com as atualizações cumulativas em dia.
- Administrador local, num console interativo (RDP). Os scripts usam `Read-Host -AsSecureString`,
  que não lê entrada redirecionada nem funciona por remoting.
- PostgreSQL instalado, com o banco `ratio`, e a API instalada como serviço.
- A pasta `observability/` do Backend, no mesmo commit da API.

1. Numa máquina com internet (no cliente, a máquina secundária), baixe os artefatos:
   ```powershell
   .\observability\Get-ObservabilityArtifacts.ps1 -Destination <pasta>
   ```
   Saída esperada: `Artefatos conferidos em '<pasta>'.` Leve a pasta e a `observability/` ao
   servidor.
2. No servidor, como administrador, instale a stack. Na primeira vez, o script pede e confirma a
   senha do `admin` do Grafana:
   ```powershell
   .\observability\Install-Observability.ps1 -ArtifactsPath <pasta>
   ```
   Saída esperada: `Observabilidade instalada:` com as versões e
   `Grafana em http://127.0.0.1:3000/monitoramento/, usuário admin...`.
3. Ligue o monitoramento do PostgreSQL. O script pede a senha do `postgres` e, se o
   `pg_stat_statements` não estiver no `shared_preload_libraries`, reinicia o serviço do PostgreSQL:
   ```powershell
   .\observability\Initialize-PostgresMonitoring.ps1 -PostgresBin '<pasta bin do PostgreSQL>' -PostgresService '<serviço do PostgreSQL>'
   ```
   Saída esperada: `Monitoramento do PostgreSQL pronto: ...`.
4. Defina `OpenTelemetry__Endpoint=http://127.0.0.1:4317` nos dois serviços da API e reinicie o
   ativo, como na doc de
   [Deploy](../deploy/README.md). Enquanto a
   DVP-68 não for concluída, esse valor se perde a cada troca de versão.
5. Peça à TI do cliente a configuração do IIS (ver
   [Configurar o IIS para o Grafana](#configurar-o-iis-para-o-grafana)).

**Como conferir:** ver [Como saber se está funcionando](#como-saber-se-está-funcionando).

**Como desfazer:** não há script de desinstalação, e o procedimento manual não foi testado.

### Atualizar a versão de um componente

**Quando:** para trocar a versão do Prometheus, do Loki, do Tempo, do Alloy, do Grafana ou do WinSW.

**Antes de começar:** a versão nova e o SHA256 do arquivo oficial.

1. Em `observability/artifacts.json`, troque `version`, `file`, `url` e `sha256` do componente.
2. Abra um PR. O workflow `Observability` baixa o arquivo novo, valida as configurações com o binário
   novo e roda o Pester e o PSScriptAnalyzer.
3. No servidor, rode de novo o `Get-ObservabilityArtifacts.ps1` e o `Install-Observability.ps1`. O
   script para os serviços do WinSW, sobrescreve os binários e mantém os dados. Ele não pede a senha
   do Grafana se o `grafana.db` já existe e preserva o `RATIO_MONITOR_DSN` (conferido numa
   reinstalação na VM).

**Como conferir:** a saída do script lista as versões; depois, ver
[Como saber se está funcionando](#como-saber-se-está-funcionando).

**Como desfazer:** volte o `artifacts.json` para a versão anterior e reinstale. O downgrade não foi
testado.

### Adicionar uma métrica nova na API

**Quando:** para um novo indicador, de negócio ou técnico.

**Antes de começar:** o .NET SDK na versão do `global.json` do Backend.

1. Crie o instrumento no meter `Ratio.Api` (`WarehouseMetrics.MeterName`), como no
   `SearchMetrics.cs`. Esse meter já está na lista `Meters` do `ObservabilityExtensions.cs`.
2. Nunca use texto do usuário como atributo.
3. Lembre do nome no Prometheus: `_` no lugar de `.`, o sufixo da unidade e `_total` em contador. Por
   exemplo, `ratio.search.empty_results` vira `ratio_search_empty_results_total`.
4. Acrescente a métrica no `TelemetryContractTests`.
5. Use a métrica num dashboard (ver [Adicionar ou mudar um dashboard](#adicionar-ou-mudar-um-dashboard)).

**Como conferir:** `dotnet test` com filtro `Observability` passa; depois, no Prometheus, a consulta
pelo nome novo traz dados.

**Como desfazer:** reverta o PR.

### Adicionar ou mudar um dashboard

**Quando:** para um painel novo ou uma consulta nova.

**Antes de começar:** Pester 5.7.1.

1. Edite o `.json` em `observability/grafana/dashboards/`, seguindo as regras que o Pester confere:
   - o `uid` começa com `ratio-`;
   - as fontes são só `prometheus`, `loki` ou `tempo`;
   - todo `rate` usa `$__rate_interval`;
   - as rotas de health ficam fora das métricas HTTP.
2. Rode os testes:
   ```powershell
   Invoke-Pester -Path observability/tests
   ```
3. No servidor, copie o `.json` para `C:\ProgramData\Ratio\observability\grafana\dashboards`, ou
   rode o `Install-Observability.ps1`, que apaga e copia de novo todos os `.json`. O Grafana relê em
   até 60 s.

**Como conferir:** abra o dashboard; nenhum painel fica com "No data" sem motivo.

**Como desfazer:** volte o arquivo anterior para a pasta.

Os dashboards são mantidos editando o `.json` à mão. O script que gerou a primeira versão ficou fora
dos repositórios e não faz parte da entrega.

### Trocar a senha do admin do Grafana

**Quando:** a senha foi perdida ou precisa ser trocada.

**Antes de começar:** administrador no servidor, num console interativo.

1. Rode:
   ```powershell
   .\observability\Reset-GrafanaAdminPassword.ps1
   ```
2. Digite a senha duas vezes: 12 caracteres, com maiúscula, minúscula, número e símbolo.
   Saída esperada: `Senha do admin do Grafana trocada.`

**Como conferir:** o login em `/monitoramento/` funciona com a senha nova, e a antiga dá erro.

**Como desfazer:** rode o script de novo, com a senha anterior.

### Rodar o teste de carga contra a homologação

**Quando:** para medir o desempenho depois de uma mudança. Nunca em produção.

**Antes de começar:** um clone do API5-Backend; o k6 no `PATH` ou em `-K6Path` (a homologação foi
validada com o k6 `2.3.0`); a sua máquina na lista de IPs permitidos da regra `k6-metricas` do IIS
da homologação.

1. Rode:
   ```powershell
   .\acceptance\k6\Invoke-LoadTest.ps1 -BaseUrl http://<homologação>
   ```
   A primeira linha mostra `Execução do k6: <testid>.`
2. No Grafana da homologação, abra "Ratio · Carga" e escolha a execução.
3. Leia o código de saída: 99 significa que um limite do `load.ts` foi reprovado. Hoje o
   `p(95)<500` ms reprova.

Resultados na VM do monitoramento (ver [Homologação](#homologação)):

| Execução | vCPU | Requisições | Falhas | P95 |
| --- | --- | --- | --- | --- |
| 19/11/2026 | 2 | não registrado | 2,65% a 6,6% | 17 s |
| 19/11/2026 | 4 | não registrado | 0% | 6,5 s a 8,7 s |
| 26/11/2026, depois das DVP-75 a DVP-78 e da carga V030 | 4 | 2.760 | 0% | 7,01 s |

**Como conferir:** no painel, os usuários virtuais sobem até 100, e a API e o banco mostram a carga
no mesmo intervalo.

**Como desfazer:** não se aplica. Os dados do k6 saem do Prometheus pela retenção de 30 dias.

### Investigar uma lentidão pelos traces e pelos logs

**Quando:** o P95 subiu ou aparecem erros 5xx.

**Antes de começar:** acesso ao Grafana.

1. Na "Ratio · Visão geral", veja o P95 e os erros 5xx.
2. Na "Ratio · API", veja "P95 por rota" e "Erros por rota e status".
3. Na tabela "Requisições acima de 1 s", abra o trace. Os spans do Npgsql mostram cada comando SQL,
   com os parâmetros.
4. No span, "Logs" abre o Loki com o mesmo `trace_id`; no Loki, o campo "TraceID" volta ao trace.
5. Na "Ratio · Banco", veja "Consultas com mais tempo acumulado no período".
6. No arquivo de log da API, procure o `TraceId` ou o `SpanId`.

**Como conferir:** a rota e a consulta lentas aparecem no trace.

**Como desfazer:** não se aplica, porque nada é alterado.

### Validar a configuração antes do PR

**Quando:** antes de abrir um PR que mexe em `observability/`.

**Antes de começar:** Pester 5.7.1, PSScriptAnalyzer 1.24.0 e o `7z`, para extrair o Alloy.

1. Rode os testes:
   ```powershell
   Invoke-Pester -Path observability/tests
   ```
2. Rode o `Invoke-ScriptAnalyzer` com `-Settings observability/PSScriptAnalyzerSettings.psd1`,
   **um arquivo por vez**.
3. Valide as configurações com os binários reais:
   ```powershell
   .\observability\tests\Test-ObservabilityConfig.ps1 -ArtifactsPath <pasta>
   ```

**Como conferir:** os três passos terminam sem erro, como o workflow `Observability`.

**Como desfazer:** não se aplica.

### Configurar o IIS para o Grafana

**Quando:** na instalação, pela TI do cliente.

**Antes de começar:** administrador no servidor.

1. URL Rewrite e ARR com o proxy ligado (`system.webServer/proxy`, `enabled = true`) e
   `preserveHostHeader = true`. O instalador do [Deploy](../deploy/README.md) já faz isso.
2. Instale a feature `Web-WebSockets`, que o Grafana Live usa.
3. Crie a regra em `globalRules`, no `applicationHost.config`:
   - `match url="^monitoramento(/.*)?$"`;
   - `action type="Rewrite" url="http://127.0.0.1:3000/monitoramento{R:1}"`;
   - `stopProcessing="true"`.

   Ela precisa ficar em `globalRules` para rodar antes da regra do `web.config` do site, que manda
   para o `index.html` tudo o que não é arquivo.
4. Só na homologação, para o k6:
   - a regra global `k6-metricas`: `^k6-metricas/?$`, só `POST`, só dos IPs permitidos, com Rewrite
     para `http://127.0.0.1:9090/api/v1/write`;
   - a regra global `k6-metricas-bloqueio`, que responde 403 ao resto.

**Como conferir:** `http://<servidor>/monitoramento/` abre o login do Grafana, e os painéis carregam
depois do login.

**Como desfazer:** apague a regra de `globalRules`.

## Como saber se está funcionando

- **Serviços** `ratio-prometheus`, `ratio-loki`, `ratio-tempo`, `Alloy` e `Grafana` com `Running` e
  automáticos, e o serviço ativo da API também:
  ```powershell
  Get-Service ratio-prometheus, ratio-loki, ratio-tempo, Alloy, Grafana, RatioApi-A, RatioApi-B
  ```
- **Prontidão:** respondem 200 `http://127.0.0.1:9090/-/ready`, `http://127.0.0.1:3100/ready`,
  `http://127.0.0.1:3200/ready`, `http://127.0.0.1:12345/-/ready` e
  `http://127.0.0.1:3000/api/health`.
- **Prometheus:** os alvos de scrape mostram só o próprio Prometheus, porque o resto chega por remote
  write. Confira por consulta:
  - `probe_success{job="integrations/blackbox/live"}` e
    `probe_success{job="integrations/blackbox/ready"}` = 1;
  - `pg_up` = 1. Se for 0, falta o `RATIO_MONITOR_DSN` ou o papel;
  - `ratio_warehouse_availability{state="ready"}` = 1;
  - `windows_service_state{state="running"}` com os serviços acima;
  - `http_server_request_duration_seconds_count` com o rótulo `http_route`.
- **Loki:** `{service_name="ratio-api"}` traz as linhas de requisição.
- **Tempo:** a busca `{resource.service.name="ratio-api"}` traz traces de `GET api/themes`, e nenhum
  de `/health`.
- **Grafana:** `http://<servidor>/monitoramento/` abre o login; depois dele, a "Ratio · Visão geral"
  mostra "API no ar" e "Dado pronto" verdes, e os seis dashboards estão na pasta "Ratio".
- **Alloy:** a interface em `http://127.0.0.1:12345` mostra os componentes saudáveis.
- **CI:** o workflow `Observability` está verde na `main` do Backend.

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| "API no ar" e "Dado pronto" vermelhos com a API funcionando | as sondas do `config.alloy` apontam para `127.0.0.1:5000`, e no deploy a API está na 5001 ou na 5002 | ainda não corrigido; está na [DVP-68](https://github.com/Concord-API/API-5/issues/380) |
| O painel de serviços não mostra a API | o filtro de serviços do Alloy não casa com `RatioApi-A` nem com `RatioApi-B` | ainda não corrigido; está na DVP-68 |
| A telemetria da API para de chegar depois de uma troca de versão | o instalador do Deploy regrava as variáveis do serviço sem o `OpenTelemetry__Endpoint` | defina de novo no serviço ativo; a correção está na DVP-68 |
| Login do Grafana funciona, mas os painéis ficam "No data" e todo `POST` e o WebSocket dão 403 por `/monitoramento/` | sem `preserveHostHeader`, o Grafana recebe `Host: 127.0.0.1:3000`, e a proteção CSRF recusa | ligue o `preserveHostHeader` no ARR |
| `/monitoramento/` abre a aplicação | a regra do Grafana está no `web.config` do site, e a regra da aplicação pega antes | ponha a regra em `globalRules` |
| O Grafana Live não conecta | falta a feature WebSocket no IIS | instale `Web-WebSockets` |
| O script fica parado esperando a senha | o `Read-Host -AsSecureString` não lê entrada redirecionada; por remoting ou PowerShell Direct, o script trava | rode o `Install-Observability.ps1` (primeira vez), o `Initialize-PostgresMonitoring.ps1` e o `Reset-GrafanaAdminPassword.ps1` num console, por RDP |
| A API não sobe: "Your Windows doesn't fully support CET" | .NET 10 num Windows Server 2022 sem atualizações; o `-p:CETCompat=false` não resolveu | instale as atualizações cumulativas (funcionou com a build 20348.5622) |
| `pg_up` = 0 logo depois da instalação | o `RATIO_MONITOR_DSN` ainda não existe, e o Alloy usa o DSN reserva sem senha | rode o `Initialize-PostgresMonitoring.ps1` |
| "Estado do DW" mostra "Banco inacessível" sem o banco ter caído | o painel soma `max(ready)*1 + max(empty)*2 + max(unavailable)*3`; num reinício da API, a série da instância anterior fica até 5 min, e duas instâncias em estados diferentes dão 3 | espere 5 min. A correção (calcular só pela instância mais recente) não tem task |
| Séries duplicadas por alguns minutos depois de reiniciar a API | cada reinício gera um `service.instance.id` novo | os dashboards agregam (`max`, `sum`); faça o mesmo num painel novo |
| "Idade da última carga" mostra semanas logo depois de uma carga | a métrica mede a idade do dado extraído do DataJud (`MAX(extracted_at)`), não a data em que a carga entrou no banco | é o esperado; só uma extração nova do pipeline baixa o valor |
| "Erros por rota e status" vazio com poucos erros | uma série nova de erro já nasce com o valor final, e o `rate()` só mostra a partir do segundo erro da mesma rota | é o esperado |
| No painel de carga, as linhas do k6 seguem retas por alguns minutos depois do teste | o Prometheus repete o último valor por até 5 min | considere o fim do teste onde as linhas ficam retas |
| O k6 mostra "Failed to send the time series data to the endpoint" | a CPU da homologação estava no limite durante o teste | os pontos chegaram mesmo assim; mantenha o intervalo padrão de 5 s (com 15 s, 6 envios falharam e só 4 pontos chegaram) |
| Teste de carga curto com poucos pontos no gráfico | `timeInterval: 60s` e coleta de 1 min | rode testes de vários minutos |
| O Alloy fica parado depois do boot na homologação | o serviço sobe antes das dependências numa VM lenta | `Start-Service Alloy`. Na VM foi ajustado à mão; não está no script |
| O PSScriptAnalyzer não acusa nada | com vários arquivos separados por vírgula no `-Path`, ele não analisa e não avisa | rode um arquivo por vez, como o workflow |
| Um script quebra no Windows PowerShell 5.1 | arquivo sem BOM ou com LF, ou `$PSScriptRoot` no valor padrão de `param()`, onde ele chega vazio | salve em UTF-8 com BOM e CRLF e resolva o padrão no corpo do script. No Git do Windows, use `git -c core.autocrlf=false add` nos `.ps1` e `.psm1` |
| Os testes .NET mandam dados para uma stack local no ar | os testes usam `http://127.0.0.1:4317`, que é o Alloy de verdade | não rode `dotnet test` com uma stack local ligada |
| P95 travado em 10 s nos painéis | o maior bucket do histograma era 10 s | já corrigido na DVP-78 |
| Busca com 500 e `TimeoutException` em `RawOpen` sob carga | pool sem limite e consultas lentas a cada busca | já corrigido nas DVP-75 a DVP-77: pool de 40 e 503 com `Retry-After` |
| Cada requisição da API gravada no Event Log | o `writeToProviders: true` repassava ao `EventLogLogger` do serviço | já corrigido na DVP-40 |

## Para continuar

**Pela metade:**

- **A instalação no cliente.** A stack nunca foi instalada no servidor real do cliente, só na VM do
  monitoramento. Instalar e conferir na VM do Deploy, com os dois slots, é um item da
  [DVP-68](https://github.com/Concord-API/API-5/issues/380), ainda aberta, que também corrige as
  sondas do Alloy, o filtro de serviços e o `OpenTelemetry__Endpoint`. Como a pasta `observability/`
  chega ao servidor e em que ordem instalar estão na doc de [Deploy](../deploy/README.md).
- **O Grafana por `/monitoramento/` só foi testado do próprio PC do time**, com repasse de porta para
  a VM. Falta abrir de outra máquina da rede, e com HTTPS.

**Tasks canceladas:**

- [DVP-48](https://github.com/Concord-API/API-5/issues/315) e
  [DVP-49](https://github.com/Concord-API/API-5/issues/316): o log de acesso do proxy no Alloy e a
  retenção dele. Hoje o IIS só aparece por contadores (`windows_iis_*`).
- [DVP-50](https://github.com/Concord-API/API-5/issues/317): regras de alerta. Não há nenhuma; o
  painel "Alertas ativos" fica vazio.
- [DVP-54](https://github.com/Concord-API/API-5/issues/321): a pasta `observability/` no pacote da
  release.
- [DVP-55](https://github.com/Concord-API/API-5/issues/322): medir a RAM, o disco e a retenção da
  stack. O consumo ao longo de dias nunca foi observado.
- [DVP-56](https://github.com/Concord-API/API-5/issues/323) a
  [DVP-58](https://github.com/Concord-API/API-5/issues/325): a documentação, os manuais e as
  checagens no ensaio de instalação. Esta doc cobre a documentação.

**Limitações aceitas:**

- A coleta é de 1 em 1 minuto.
- Os traces vêm só de requisições HTTP.
- O painel "Ratio · Carga" vai para a produção e lá fica vazio.
- Não há desinstalação por script.
- Alguns ajustes existem só na VM do monitoramento e ficam só lá: o início do Alloy depois do boot, a
  regra `k6-metricas` do IIS e o intervalo de 5 s nos gráficos do k6.

**Melhorias sugeridas:**

- Corrigir a conta do "Estado do DW" para usar só a instância mais recente da API.
- Um script de desinstalação.
- Medir o disco depois de 30 dias e revisar a retenção.

**Ainda não definido:**

- Se o cliente vai precisar de outro valor no `domain` do Grafana. Ficou no padrão (`localhost`) e
  funcionou com o `Host` repassado.
- O motivo dos números de retenção (30 e 15 dias).
- A causa da exaustão do pool na DVP-77 não foi provada por medição direta: faltou o
  `log_connections` durante uma carga.

**Acessos para quem assumir:**

- Administrador local do servidor, por RDP (no cliente, quem tem é a TI).
- A conta `admin` do Grafana.
- A senha do `postgres`, só para rodar o `Initialize-PostgresMonitoring.ps1`. A senha do
  `ratio_monitor` não precisa ser conhecida: ela fica no `RATIO_MONITOR_DSN`.
- Permissão de escrita no API5-Backend.
- Na homologação, o IP liberado na regra `k6-metricas`.

## Referências

**Tasks e PRs** (issues no API-5, PRs no API5-Backend):

| Task | Feita por | PR |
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
| [DVP-40](https://github.com/Concord-API/API-5/issues/293) Send the API logs only to the file and OTLP, and read the warehouse metrics after the migration | `thiagosabreu` | [#119](https://github.com/Concord-API/API5-Backend/pull/119) e [#147](https://github.com/Concord-API/API5-Backend/pull/147) |
| [DVP-42](https://github.com/Concord-API/API-5/issues/309) Export traces with OpenTelemetry when configured | `thiagosabreu` | [#158](https://github.com/Concord-API/API5-Backend/pull/158) |
| [DVP-43](https://github.com/Concord-API/API-5/issues/310) Instrument Npgsql and drop the health endpoints from traces | `thiagosabreu` | [#160](https://github.com/Concord-API/API5-Backend/pull/160) |
| [DVP-44](https://github.com/Concord-API/API-5/issues/311) Add the span id to the file log | `thiagosabreu` | [#162](https://github.com/Concord-API/API5-Backend/pull/162) |
| [DVP-45](https://github.com/Concord-API/API-5/issues/312) Test the traces contract | `thiagosabreu` | [#163](https://github.com/Concord-API/API5-Backend/pull/163) |
| [DVP-46](https://github.com/Concord-API/API-5/issues/313) Add Tempo to the installation: WinSW, configuration and script | `thiagosabreu` | [#159](https://github.com/Concord-API/API5-Backend/pull/159) |
| [DVP-47](https://github.com/Concord-API/API-5/issues/314) Provision the Tempo data source with trace-to-log correlation | `thiagosabreu` | [#164](https://github.com/Concord-API/API5-Backend/pull/164) |
| [DVP-51](https://github.com/Concord-API/API-5/issues/318) Publish Grafana under /monitoramento/ through the reverse proxy | `thiagosabreu` | [#183](https://github.com/Concord-API/API5-Backend/pull/183) |
| [DVP-52](https://github.com/Concord-API/API-5/issues/319) Run Alloy, Prometheus, Loki, Tempo and Grafana on the homologation environment | `thiagosabreu` | sem PR: é a instalação na VM |
| [DVP-53](https://github.com/Concord-API/API-5/issues/320) Collect homologation Postgres metrics with pg_stat_statements through a monitor-only role | `thiagosabreu` | sem PR: é a instalação na VM |
| [DVP-60](https://github.com/Concord-API/API-5/issues/371) Send the k6 results to Prometheus and show them on a Grafana dashboard | `thiagosabreu` | [#185](https://github.com/Concord-API/API5-Backend/pull/185) |
| [DVP-75](https://github.com/Concord-API/API-5/issues/404) Cache the search filter options until the next load | `thiagosabreu` | [#187](https://github.com/Concord-API/API5-Backend/pull/187) |
| [DVP-76](https://github.com/Concord-API/API-5/issues/405) Expand the search synonyms once per search | `thiagosabreu` | [#188](https://github.com/Concord-API/API5-Backend/pull/188) |
| [DVP-77](https://github.com/Concord-API/API-5/issues/406) Bound the database connection pool and stop answering 500 when it times out | `thiagosabreu` | [#189](https://github.com/Concord-API/API5-Backend/pull/189) |
| [DVP-78](https://github.com/Concord-API/API-5/issues/407) Extend the API latency histogram beyond 10 s | `thiagosabreu` | [#190](https://github.com/Concord-API/API5-Backend/pull/190) |

**Ferramentas e versões:**

- [Prometheus 3.15.0](https://github.com/prometheus/prometheus/releases/tag/v3.15.0).
- [Loki 3.7.8](https://github.com/grafana/loki/releases/tag/v3.7.8).
- [Tempo 3.1.1](https://github.com/grafana/tempo/releases/tag/v3.1.1).
- [Alloy 1.20.1](https://github.com/grafana/alloy/releases/tag/v1.20.1).
- [Grafana 13.2.3](https://grafana.com/docs/grafana/latest/), MSI em `dl.grafana.com` (ver o
  `artifacts.json`).
- [WinSW 2.12.0](https://github.com/winsw/winsw/releases/tag/v2.12.0).
- [OpenTelemetry .NET](https://github.com/open-telemetry/opentelemetry-dotnet):
  `OpenTelemetry.Extensions.Hosting` 1.19.1, `OpenTelemetry.Exporter.OpenTelemetryProtocol` 1.19.1 e
  `OpenTelemetry.Instrumentation.AspNetCore` 1.19.0.
- Serilog: `Serilog.AspNetCore` 9.0.0 e `Serilog.Sinks.File` 6.0.0. Npgsql 9.0.3.
- [k6 2.3.0](https://github.com/grafana/k6/releases/tag/v2.3.0), usado no teste da homologação.
- Pester 5.7.1 e PSScriptAnalyzer 1.24.0, usados no workflow `Observability`.

**Docs das outras frentes:** [Deploy](../deploy/README.md), que instala a stack no cliente, e
[CI](../ci/README.md), dona do `Acceptance` e do k6 dentro dele.
