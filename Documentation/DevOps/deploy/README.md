# Deploy

The Deploy front takes the GitHub release to the client's server: it installs or updates Ratio
without taking the system down, checks the new version before it serves the user and goes back to
the previous version when something goes wrong. It also keeps the homologation VM that simulates the
client's server.

See the portuguese(br) version [here](../../pt_br/DevOps/deploy/README.md).

| | |
| --- | --- |
| Built by | `IsaacOliveiraSouza` |
| Repositories | [API5-Backend](https://github.com/Concord-API/API5-Backend) (install scripts in [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy) and API releases), [API5-Frontend](https://github.com/Concord-API/API5-Frontend) (web releases), [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline) (load) |
| Tasks | [DVP-09](https://github.com/Concord-API/API-5/issues/256), [DVP-10](https://github.com/Concord-API/API-5/issues/255), [DVP-11](https://github.com/Concord-API/API-5/issues/257), [DVP-13](https://github.com/Concord-API/API-5/issues/182), [DVP-68](https://github.com/Concord-API/API-5/issues/380), [DVP-88](https://github.com/Concord-API/API-5/issues/449) |
| Updated on | Dec 9, 2026 |

## Overview

The front does four things:

1. **Takes the release to the server:** copies the release zips to a folder on the server and checks
   the hash of each one.
2. **Installs or updates Ratio without taking the system down:** starts the new version next to the
   one that is live, rehearses it and only then switches.
3. **Goes back to the previous version:** on its own, if the installation fails, or with one click,
   if the new version causes trouble later.
4. **Keeps the homologation environment:** a VM with Windows Server 2022, IIS and PostgreSQL 16 that
   reproduces the client's server.

**The team has no access to the client's server**, the **main machine**, where Ratio runs. It only
reaches a **secondary machine**, on the client's network and with internet access. From there,
`enviar-ratio.bat` writes to the `ratio-entrada` shared folder on the main machine, and that is the
team's only contact with production. On the main machine, the client's IT runs everything: the
installation, the roll back, the `dw` load and the monitoring. That is why the deploy is triggered
by people, with two `.bat` files: the "automatic" part is what happens after the click, when the
script checks, installs, rehearses, switches and, if needed, undoes on its own.

In the rest of this doc, "server" means the main machine.

Where the front fits in the process:

1. Merge into `main`.
2. The `Backend Release` and `Frontend Release` workflows publish the zips and the `.sha256` files to
   GitHub Releases. This belongs to the [CI](../ci/README.md#backend-and-frontend-release) front.
3. **Deploy:** on the secondary machine, someone from the team builds the releases folder and runs
   `enviar-ratio.bat`, which writes to the server's input folder.
4. **Deploy:** the client's IT runs `instalar-ratio.bat` on the server.

What the front depends on:

- **[CI](../ci/README.md) (`victorgsnogueira`):** the name and format of the artifacts:
  `ratio-api-<tag>-win-x64.zip` and `ratio-web-<tag>.zip`, each with its `.sha256`.
- **Pipeline:** the `load-<date>-<schema version>` release with the `dw` load
  ([load release](../ci/README.md#load-release-pipeline)).
- **Backend:** the API runs the migrations on startup (DbUp, in `DatabaseMigrationService`) and
  exposes `/health` and `/health/ready`.
- **Client:** provides PostgreSQL to the team's specification and Windows Server with IIS.

Who it talks to: **[Monitoring](../monitoring/README.md) (`thiagosabreu`)**. The `observability/`
scripts run on the same server, after the first deploy (DVP-68).

What breaks if the front stops:

- no new version reaches the client;
- there is no safe way to roll a version back;
- the homologation environment stops reproducing the client's server, and installation errors only
  show up at the client.

## What exists

### Installation package

The scripts are in the [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy)
folder of API5-Backend, with a short `README.md` that points to this doc. The prerequisite MSIs are
not in the repository: they are downloaded from the official links (see [References](#references)).

| Item | Where it lives | What it is for |
| --- | --- | --- |
| `enviar-ratio.bat` and `enviar-ratio.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy) | 1st `.bat`. Runs on the secondary machine: copies the installer, the version and the prerequisites to the server's input folder and checks the hash. Does not copy the load |
| `instalar-ratio.bat` and `instalar-ratio.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy) | 2nd `.bat`. Runs on the server: installs or updates in 8 steps, without stopping the site |
| `voltar-versao.bat` and `voltar-versao.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy); the installer copies them to `C:\Ratio\` | goes back to the kept version, without stopping the site |
| `ratio-comum.ps1` | [`deploy/`](https://github.com/Concord-API/API5-Backend/tree/main/deploy); the installer copies it to `C:\Ratio\` | functions the three scripts use: log, state, services, IIS and HTTP tests |
| `web.config` (template) | [`deploy/web.config`](https://github.com/Concord-API/API5-Backend/blob/main/deploy/web.config) | IIS rules; the installer replaces `__PORTA_API__` with the slot's port |
| `enviar-para-producao.bat` | releases folder of the demo, outside the repository | shortcut that calls `enviar-ratio.bat` with the destination filled in |
| Releases folder | secondary machine, for example `ratio-releases\` | `enviar-ratio.*` at the root, `instalador\`, `pre-requisitos\` and one folder per version, named after the API tag (`<api-tag>\`), with one `ratio-api-*`, one `ratio-web-*` and the `.sha256` files. The send and the installer only recognize folders in the `vX.Y.Z` format |
| Prerequisites | `ratio-releases\pre-requisitos\` | `rewrite_amd64_en-US.msi` (URL Rewrite 2.1), `requestRouter_amd64.msi` (ARR 3.0) and `MicrosoftEdgeEnterpriseX64.msi` |
| Frontend `web.config` | [`API5-Frontend/ratio/apps/web/public/web.config`](https://github.com/Concord-API/API5-Frontend/blob/main/ratio/apps/web/public/web.config) | goes inside `ratio-web-*.zip`, with the API fixed at `127.0.0.1:5000`. **The installer overwrites it** with the template |

### At the client

| Item | Where it lives | What it is for |
| --- | --- | --- |
| Secondary machine | client's network, with internet access | where the team downloads the releases and runs the send. How the team reaches it does not change the process |
| Input folder | server, `C:\RatioEntrada`, shared as `ratio-entrada` (SMB, port 445) | destination of the 1st `.bat` and where the 2nd is run from; the load zip and the monitoring artifacts also arrive through it |
| `RatioApi-A` service | Windows, `127.0.0.1:5001`, account `NT SERVICE\RatioApi-A` | API of slot A |
| `RatioApi-B` service | Windows, `127.0.0.1:5002`, account `NT SERVICE\RatioApi-B` | API of slot B |
| `Ratio` site | IIS, port 80, `Ratio` pool (no managed .NET) | serves the active version's `web\`; the `web.config` forwards `api/*` and `health*` to the active slot's port |
| `Ratio-previa` site | IIS, `127.0.0.1:8090` | exists only during the installation and the roll back: rehearsal of the new version before the switch |
| `Default Web Site` | IIS | stopped and set to `serverAutoStart False` by the installer |
| `Ratio API` rule | `web.config` | `^(api/.*\|health(/.*)?)$` → `http://127.0.0.1:<port>/{R:1}` (reverse proxy) |
| `Ratio SPA` rule | `web.config` | anything that is not a file or a folder goes to `/index.html` (frontend routes) |
| Headers and cache | `web.config` | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: same-origin`; removes `X-Powered-By`. Cache off (`DisableCache`), except in `assets`, cached for 365 days |
| ARR proxy | `system.webServer/proxy` in `applicationHost.config` | `enabled=True`, `preserveHostHeader=True`, `reverseRewriteHostInResponseHeaders=False` |
| Firewall | `IIS-WebServerRole-HTTP-In-TCP` rule | only port 80 open to the network; the API and the database stay on loopback only |
| Version folders | `C:\Ratio\versoes\<version>-<slot>-<date>\{api,web}` | one folder per installation; only the two that `estado.json` mentions are kept |
| `estado.json` | `C:\Ratio\estado.json` | `ativo` and `anterior` (`versao`, `slot`, `pasta`) and `atualizadoEm` |
| Logs | `C:\ProgramData\Ratio\logs\` | `instalacao-<date>.log`, `voltar-versao-<date>.log`, `ratio-A-*.log` and `ratio-B-*.log` (Serilog, one per day) |
| `ConexaoBanco` | registry, `HKLM\SOFTWARE\Ratio`, readable only by administrators and SYSTEM | the database connection, written on the 1st installation and copied to each service |
| Service variables | registry, `HKLM\SYSTEM\CurrentControlSet\Services\RatioApi-<slot>\Environment` | `ASPNETCORE_ENVIRONMENT=Production`, `ConnectionStrings__Ratio`, `Kestrel__Endpoints__Http__Url` and `Serilog__WriteTo__0__Args__path`. The installer rewrites this whole list on every switch |
| `OpenTelemetry__Endpoint` | **not set yet** | with DVP-68, `Install-Observability.ps1` writes `http://127.0.0.1:4317` to `HKLM\SOFTWARE\Ratio` and the installer puts the value on both services. Today, set by hand, it is lost on the next switch |

The active slot's service starts as `delayed-auto`; the other is `demand` (stopped), keeping the
previous version. Both restart on their own if they crash: `restart/5000/restart/5000/restart/30000`.

### Homologation

| Item | Where it lives | What it is for |
| --- | --- | --- |
| `ratio-ws` VM | VirtualBox on `IsaacOliveiraSouza`'s computer, outside any repository; reached locally, through VirtualBox's host-only network | Windows Server 2022 that simulates the client's server |
| `ratio-demo` VM | clone of `ratio-ws` at the "ready for demo" point, packed into `demo-ratio.7z` (local) | a copy that can be taken elsewhere to present or test on another computer |
| VM credentials | `ratio-ws-credenciais.txt` on `IsaacOliveiraSouza`'s computer and `senhas-da-vm.txt` in the demo package | the VM's Administrator, the `postgres` superuser and the `ratio_api` user |

### Releases, monitoring and URLs

| Item | Where it lives | What it is for |
| --- | --- | --- |
| API and web releases | [API5-Backend](https://github.com/Concord-API/API5-Backend/releases) and [API5-Frontend](https://github.com/Concord-API/API5-Frontend/releases) | `ratio-api-<tag>-win-x64.zip`, `ratio-web-<tag>.zip` and the `.sha256` files |
| Load release | [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline/releases), tags `load-<YYYYMMDD>-<VNNN>` | `ratio-load-<tag>.zip`, `.sha256` and `ratio-load.manifest.json` |
| Observability | [`API5-Backend/observability/`](https://github.com/Concord-API/API5-Backend/tree/main/observability), from the [Monitoring](../monitoring/README.md) front | `Get-ObservabilityArtifacts.ps1`, `Install-Observability.ps1`, `Initialize-PostgresMonitoring.ps1` and `Reset-GrafanaAdminPassword.ps1`; Grafana at `127.0.0.1:3000`, published under `/monitoramento/` |
| URLs | `http://<server>/` | the website, `/tema/<id>`, `/api/themes`, `/health` and `/health/ready` |

The deploy uses no GitHub Actions, no secrets, no repository variables and no scheduled task: a
person triggers the installation (see [Decisions](#delivery-through-two-bat-files-triggered-by-people-dvp-10)).

## How it works

### Trigger, input and output

- **Trigger:** a person. The team runs the send on the secondary machine and the client's IT runs
  the installation on the server.
- **Input:** a folder named after the API tag, with `ratio-api-*-win-x64.zip`, `ratio-web-*.zip` and
  the `.sha256` files. The API and the web have their own tags: the `v2.6.0` package used on the VM
  had API `v2.6.0` and web `v2.4.0`, and the Frontend's `v1.0.0` release published
  `ratio-web-v0.8.0.zip`.
- **Output:** the new version live on the `Ratio` site, the previous one kept in the other slot,
  `estado.json` updated and the `instalacao-<date>.log` log.

```mermaid
flowchart TD
    A["Merge into main"] --> B["Backend Release and Frontend Release:<br/>zips and .sha256 on GitHub"]
    B --> C["Team, on the secondary machine:<br/>gh release download"]
    C --> D["enviar-ratio.bat:<br/>copies and checks the hash"]
    D --> E["Server: input folder"]
    E --> F["Client's IT: instalar-ratio.bat,<br/>steps 1 to 5: server, Edge,<br/>files, database and IIS"]
    F -->|something missing| X["Stops without changing anything"]
    F --> G["Step 6: starts the version in the free slot;<br/>the API migrates the database"]
    G -->|failed| Y["Undoes the slot;<br/>the site stays the same"]
    G --> H["Step 7: rehearsal on Ratio-previa"]
    H -->|failed| Y
    H --> I["Step 7: switches the Ratio site folder<br/>and tests through port 80"]
    I -->|failed| Z["Restores the folder and undoes the slot"]
    I --> J["Step 7: waits 10 s, stops the old slot<br/>and writes estado.json"]
    J --> K["Step 8: final check"]
    K -.->|if needed| R["voltar-versao.bat:<br/>back to the kept slot"]
```

### Who runs what

| Who | Where | Account | What they run |
| --- | --- | --- | --- |
| Team | secondary machine | `ratio-envio`, local account: write access to `ratio-entrada` only, no administrator | builds the releases folder and runs `enviar-ratio.bat`; downloads the load and the monitoring artifacts and takes them to the input folder |
| Client's DBA | client's database | PostgreSQL superuser | prepares the database before the first installation |
| Client's IT | server | administrator | the one-time preparation (first installation) and the monitoring. **Today also the updates and the roll back**, because the scripts require administrator |
| Client's IT | server | database user, with `psql`, no Windows administrator | the `dw` load |
| Client's IT | server | `ratio-operador`, local account, with limited access | the updates and the roll back, **once the scripts run without administrator** (see [Running without administrator](#running-without-administrator)) |

### The send: `enviar-ratio.bat`

Runs on the secondary machine, with the destination as an argument and, optionally, the version. It
has 4 steps:

1. checks the source: the scripts in `instalador\`, the `pre-requisitos\` folder and the version
   folder, the newest `vX.Y.Z` or the one requested, with one API zip and one web zip, each with its
   `.sha256`;
2. tests writing to the destination and creates the folder if it does not exist;
3. copies with `robocopy /E /Z /R:3 /W:5`: `instalador\` to the root of the destination, the version
   to `<destination>\<version>` and `pre-requisitos\` to `<destination>\pre-requisitos`;
4. checks each file against the source and each zip against its `.sha256`.

On any failure, it exits with code 1 and an `ERRO` line. The log stays on the secondary machine, in
`%TEMP%\ratio-envio-<date>.log`.

### The installation: `instalar-ratio.bat`

Runs on the server, from the input folder, and asks for elevation. It has 8 steps:

| Step | What it does |
| --- | --- |
| 1. Server | checks administrator, Windows Server 2019 or newer (refuses desktop Windows) and 5 GB free on `C:`. Stops if it finds the `RatioApi` service, from an installation in the old format. Reads `estado.json` |
| 2. Browser | checks for Edge 111 or newer; if missing, installs the MSI from `pre-requisitos\` (`-ForcarEdge` forces it) |
| 3. Files | picks the newest `vX.Y.Z` folder (or the one in `-Versao`), requires one API zip and one web zip and checks the hash of each. Also checks the `web.config`, `voltar-versao.*` and the URL Rewrite and ARR MSIs. If the version is already the active one, stops with "nada a fazer" (`-Reinstalar` forces it) |
| 4. Database | uses the saved connection or asks for it (`-BancoServidor`, `-BancoPorta`, `-BancoNome`, `-BancoUsuario`, `-BancoSenha`, `-ReconfigurarBanco`) and tests TCP. If there is `psql` on the server, checks PostgreSQL 16 or newer, `unaccent`, `pg_trgm` and the `CREATE` permission; without `psql`, it only warns |
| 5. IIS | features, URL Rewrite, ARR, proxy, pool, `Default Web Site` stopped and the port 80 firewall rule |
| 6. Free slot | extracts into a new folder, generates the `web.config` with the slot's port, configures the free slot's service (A, on the first installation), starts it and waits up to 90 s for `/health`. Then checks `/health/ready`: with no load, it only warns; but if the live version has a load and the new one does not, it stops with "banco diferente?". On failure, it undoes the slot and does not touch the site |
| 7. Switch | rehearses on `Ratio-previa` (`/`, `/tema/1`, `/health` and `/api/themes`). On the first installation, creates the `Ratio` site on port 80; on later ones, switches the site's `physicalPath`. Tests through port 80, waits 10 s and stops the old slot. Finally, writes `estado.json` and the connection to the registry, copies `voltar-versao.*` and `ratio-comum.ps1` to `C:\Ratio` and deletes the version folders that `estado.json` does not mention. If it fails after the switch, it restores the `physicalPath` and undoes the slot |
| 8. Check | tests again through IIS and checks the active slot running and automatic and the API on loopback only. It only checks: if it fails here, the switch has already happened, and the way out is the [roll back](#roll-back-to-the-previous-version) |

Steps 1 to 5 only check and prepare: if something is missing, the script stops before touching what
is live. When it starts in the new slot, the API runs the pending migrations (DbUp) on the database.

### The two slots

There are always two API services, `RatioApi-A` on port 5001 and `RatioApi-B` on 5002. One is live
and the other keeps the previous version, stopped. The new version always goes into the stopped
slot, and the switch is made by changing the folder (`physicalPath`) of the `Ratio` site to the new
version's folder, whose `web.config` points to the new slot's port. IIS uses the new folder on the
next request, without restarting the site.

`estado.json` says which slot is active and which keeps the previous version, and each slot points
to its own folder in `C:\Ratio\versoes\`. That is why each installation creates a new folder,
`<version>-<slot>-<date>`, and the ones `estado.json` no longer mentions are deleted.

### Roll back: `voltar-versao.bat`

It sits in `C:\Ratio\` after the first installation. It has 4 steps:

1. checks that there is an `anterior` version in `estado.json` and that its folder is still in
   `C:\Ratio\versoes\`. Then asks Y/N (S/N); `-Sim` skips the question;
2. points the previous slot's service back to the kept folder, with the connection from the registry,
   starts it and waits up to 90 s for `/health`. On failure, it stops the service and nothing
   changes;
3. rehearses on `Ratio-previa`, switches the `physicalPath` and tests through port 80. Waits 10 s,
   stops the current slot and swaps `ativo` and `anterior` in `estado.json`. If it fails after the
   switch, it puts the site back on the current version;
4. tests again through IIS (final check).

**The database does not roll back:** only the application.

### Database and load

The database belongs to the client: the team specifies it and the client's DBA creates it. The API
creates and updates the schema on its own on startup. The `dw` load is a separate step, done with
`psql`, and is not part of the installer (see [Apply a new `dw` load](#apply-a-new-dw-load)).

### Configuration outside the package

None of the server's configuration lives inside the version folder, which is disposable. The
database connection is kept in `HKLM\SOFTWARE\Ratio\ConexaoBanco` and copied into each service's
environment variables (`Environment`). That way, switching versions does not lose configuration.

`Configurar-Servico`, in `ratio-comum.ps1`, rewrites the service's whole `Environment`, with a fixed
list of 4 variables. It runs on the new slot on every installation and on the previous slot on every
roll back. **A variable set by hand on the service is lost on the next switch:** anything that must
always apply has to be in that list.

## Decisions

### IIS with URL Rewrite and ARR as the reverse proxy

- **Context:** the client requires IIS.
- **Alternatives:** NGINX with WinSW, in the first draft of 10/21.
- **Why:** it is the client's requirement.
- **Consequences:** two more MSIs in `pre-requisitos\` and one `web.config` per version.

### Delivery through two `.bat` files, triggered by people (DVP-10)

- **Context:** the team has no access to the client's server; it only writes to its input folder,
  from the secondary machine.
- **Alternatives:** a GitHub workflow taking the release with secrets, which was the original text
  of DVP-10; a scheduled task applying the version at boot, in the 10/21 design.
- **Why:** without access, no team process reaches the server. The `.bat` files work the same on the
  VM and at the client.
- **Consequences:** there are no secrets and no deploy workflow. The "automatic" part is inside the
  server (checks, switch and rollback), not in the trigger.

### Blue-green with two fixed services and a `physicalPath` switch

- **Context:** update without taking the system down.
- **Alternatives:** stop, replace and start, in the first draft.
- **Why:** the `physicalPath` switch applies on the next request. Measured: 0 failures during the
  switches.
- **Consequences:** two ports, `estado.json` and one `web.config` generated per slot.

### Rehearsal on `Ratio-previa` before the switch

- **Context:** a broken `web.config` only showed up after the switch: about 7 s of 500 errors (64 of
  402 requests in the test).
- **Alternatives:** switch and test afterwards.
- **Why:** the error shows up before the user sees it. 0 failures in the test.
- **Consequences:** one more site, at `127.0.0.1:8090`, during the installation.

### Automatic rollback on failure and a manual `voltar-versao.bat`

- **Context:** there has to be a safe way back.
- **Alternatives:** manual rollback only.
- **Why:** a failure during the installation cannot take the site down.
- **Consequences:** the rollback restores the application, **not the database**.

### Migrations only add (expand → contract)

- **Context:** during the switch and after a rollback, the previous version runs on the database
  already migrated by the new one.
- **Alternatives:** not applicable.
- **Why:** without it, the rollback breaks.
- **Consequences:** it is a rule for the backend team: removing or renaming a column or table only in
  a later version.

### The team specifies the database and the client installs it

- **Context:** the database belongs to the client.
- **Alternatives:** the installer installing PostgreSQL, in the 10/21 draft.
- **Why:** the database belongs to the client.
- **Consequences:** the installer only validates. The specification is PostgreSQL 16 or newer, a
  database with ICU `pt-BR`, an owner user, `unaccent` and `pg_trgm` (see
  [Prepare the database on a new server](#prepare-the-database-on-a-new-server)).

### The API user owns the database

- **Context:** the API migrates the database on startup and needs DDL.
- **Alternatives:** a `SELECT`-only user.
- **Why:** without DDL, the migrations fail.
- **Consequences:** the Backend's `appsettings.Production.example.json` still says `<read-only-user>`
  and has to be fixed (see [Carrying on](#carrying-on)).

### `web.config` generated by the installer from a template

- **Context:** the API port changes with the slot.
- **Alternatives:** use the `web.config` from the frontend zip, with port 5000 fixed and `api/` only.
- **Why:** only this way does the proxy follow the slot.
- **Consequences:** the frontend's `web.config` is overwritten on installation.

### Configuration outside the package

- **Context:** switching the version cannot lose configuration.
- **Alternatives:** an `appsettings.Production.json` inside the version folder.
- **Why:** the version folder is disposable.
- **Consequences:** the database password sits in the services' `Environment`, which local users can
  read. Accepted on a server used only by administrators.

### Edge 111 or newer on the server, installed by the package

- **Context:** the frontend uses Tailwind v4, and the Edge 86 that comes with the Windows Server 2022
  ISO shows the page without styles.
- **Alternatives:** not requiring it.
- **Why:** the server also opens the system.
- **Consequences:** an MSI of about 205 MB in the package. The workstations remain the client's
  responsibility.

### `.sha256` check on the send and on the installation

- **Context:** a file can get corrupted while being copied.
- **Alternatives:** check only on the send.
- **Why:** the server does not trust the path.
- **Consequences:** the send fails with `ERRO` if the hash does not match, and the installation also
  checks.

### Homologation VM on VirtualBox, with BIOS (DVP-09)

- **Context:** simulate the client: Windows Server 2022, IIS and PostgreSQL 16.
- **Alternatives:** Hyper-V directly; UEFI.
- **Why:** UEFI hangs when VirtualBox runs on top of Hyper-V.
- **Consequences:** snapshots only with the VM turned off.

## How to

From an empty server to Ratio live, the order is:

1. [Prepare the database on a new server](#prepare-the-database-on-a-new-server) (client's DBA).
2. [Build the releases folder](#build-the-releases-folder) (team, on the secondary machine).
3. [Send to the server](#send-to-the-server) (team, on the secondary machine).
4. [Install for the first time or update the version](#install-for-the-first-time-or-update-the-version)
   (client's IT).
5. [Apply a new `dw` load](#apply-a-new-dw-load) (the team takes the zip, the client's IT applies
   it).
6. [Install the monitoring after the first deploy](#install-the-monitoring-after-the-first-deploy)
   (the team downloads the artifacts, the client's IT installs).

What the client needs to have:

- **Server:** Windows Server 2019 or newer, with the cumulative updates installed, 5 GB free on `C:`,
  a local administrator account for the IT, port 80 open to the workstations, port 445 (SMB) open to
  the secondary machine and access to PostgreSQL. The minimum CPU and memory are not defined yet (see
  [Carrying on](#carrying-on)).
- **Secondary machine:** on the client's network, with internet access, with `gh` and with write
  access to the server's `ratio-entrada` folder.

### Prepare the database on a new server

**When:** before the first installation.

**Before you start:** PostgreSQL 16 or newer and a superuser.

1. Create the API user. The password cannot contain quotes or semicolons:
   ```sql
   CREATE ROLE ratio_api LOGIN PASSWORD '<password>';
   ```
2. Create the database:
   ```sql
   CREATE DATABASE ratio OWNER ratio_api TEMPLATE template0 ENCODING 'UTF8'
     LOCALE_PROVIDER icu ICU_LOCALE 'pt-BR' LOCALE 'pt-BR';
   ```
3. Connect to the database and create the extensions:
   ```sql
   \c ratio
   CREATE EXTENSION IF NOT EXISTS unaccent;
   CREATE EXTENSION IF NOT EXISTS pg_trgm;
   ```
4. Allow access to the database from the Ratio server.

**How to check:** during the installation, step 4 shows `OK PostgreSQL 16, extensoes unaccent e
pg_trgm, usuario ... com permissao de criar tabelas`.

**How to undo:** `DROP DATABASE ratio;` and `DROP ROLE ratio_api;`.

### Build the releases folder

**When:** for each version.

**Before you start:** on the secondary machine, `gh` authenticated (the repositories are public) and
the prerequisite MSIs downloaded from the official links (see [References](#references)). Each
repository has its own tag. The rule is to take the newest API release with the newest web release,
at the time the package is built. The packages used on the VM were:

| Package | API | Web |
| --- | --- | --- |
| `v2.6.0` | `v2.6.0` | `v2.4.0` |
| `v3.0.0` | `v3.0.0` | `v3.0.0` |

1. Download the API. The package folder is named after the API tag:
   ```
   gh release download <api-tag> -R Concord-API/API5-Backend -p "ratio-api-*" -D ratio-releases\<api-tag>
   ```
2. Download the web into the same folder:
   ```
   gh release download <web-tag> -R Concord-API/API5-Frontend -p "ratio-web-*" -D ratio-releases\<api-tag>
   ```
3. Download the scripts from the Backend's `main`:
   ```
   gh repo clone Concord-API/API5-Backend API5-Backend -- --depth 1
   ```
4. Copy the scripts from the `API5-Backend\deploy\` folder to `ratio-releases\`: `enviar-ratio.bat`
   and `enviar-ratio.ps1` at the root; `instalar-ratio.*`, `voltar-versao.*`, `ratio-comum.ps1` and
   `web.config` in `instalador\`. The folder's `README.md` does not go to the server.
5. Put the MSIs in `pre-requisitos\`.

**How to check:** during the send, step 1 shows `OK versao a enviar: <api-tag>`.

**How to undo:** delete the `<api-tag>` folder.

### Send to the server

**When:** after building the releases folder.

**Before you start:** on the secondary machine, with the `ratio-envio` account, which only needs the
**Change** permission on the `ratio-entrada` share and **Modify** on `C:\RatioEntrada`, with no
administrative access. If a credential is needed:
```
net use \\<server>\ratio-entrada /user:<server or domain>\<user>
```

1. Run the send. The destination can be the share or a local folder; the 2nd argument, optional, is
   the version:
   ```
   enviar-ratio.bat \\<server>\ratio-entrada
   ```
   Expected output: the 4 steps with `OK` and `Envio concluido: versao vX.Y.Z em ...`. If you get
   `ERRO`, the log path shows right below, in `%TEMP%`.

**How to check:** the input folder has the installer, the version folder and the prerequisites.

**How to undo:** delete the contents of the input folder.

### Install for the first time or update the version

**When:** on the first installation and for each new version.

**Before you start:** the client's IT, with an administrator account on the server; the database
prepared; the first time, the database connection details.

1. Open `C:\RatioEntrada`.
2. Double-click `instalar-ratio.bat` and accept the elevation.
3. The first time, answer the database server, port, database, user and password.

Expected output: the 8 steps and the `RATIO vX.Y.Z NO AR` banner with the URLs. Then
`Versao anterior guardada: ... Para voltar a ela: C:\Ratio\voltar-versao.bat` and
`Log desta execucao: C:\ProgramData\Ratio\logs\instalacao-<date>.log`.

**How to check:** see [How to tell it is working](#how-to-tell-it-is-working).

**How to undo:** [Roll back to the previous version](#roll-back-to-the-previous-version).

### Apply a new `dw` load

**When:** after the first installation and for each new `load-*` release.

**Before you start:**

- The team downloads the load on the secondary machine. The client's IT applies it on the server,
  with `psql` 16 and the database user's password; no Windows administrator is needed.
- The load has to be **at the same schema version as the live API**: `load-20261025-V030` requires
  the `V030__keep_themes_with_every_search_term.sql` migration, which is the last one in `v2.6.0`,
  in `v3.0.0` and on the Backend's `main`.

1. On the secondary machine, the team downloads the load:
   ```
   gh release download load-20261025-V030 -R Concord-API/API5-Pipeline -p "ratio-load-*" -D carga
   ```
2. The team copies the `carga` folder to the server's input folder. `enviar-ratio.bat` does not copy
   the load: the copy is done by hand.
3. On the server, the IT checks the hash. The result has to match the 1st field of
   `carga\ratio-load-20261025-V030.zip.sha256`:
   ```powershell
   (Get-FileHash carga\ratio-load-20261025-V030.zip -Algorithm SHA256).Hash.ToLower()
   ```
4. Extract:
   ```powershell
   Expand-Archive carga\ratio-load-20261025-V030.zip -DestinationPath carga
   ```
5. Apply:
   ```
   psql -h <database server> -U <API user> -d <database> -v ON_ERROR_STOP=1 -f carga\ratio-load.sql
   ```

The file runs in a single transaction: it checks the schema version, runs `TRUNCATE` on the `dw`
tables, `COPY`, `setval` on the sequences and `REFRESH MATERIALIZED VIEW` on 11 views. It aborts
with:

- `Versão de schema diferente: o arquivo de carga é da ... e o banco está na ...`, if the schema does
  not match;
- `O banco não foi migrado pela API: suba a API antes de carregar o arquivo.`, if the API has not
  started on that database yet.

**How to check:** `/health/ready` goes from 503 `sem carga publicada` to 200
`{"status":"Pronto","lastExtractionAt":...}`.

**How to undo:** apply the previous load. The file runs `TRUNCATE` before loading.

### Roll back to the previous version

**When:** the new version is live and has a problem.

**Before you start:** the client's IT, with an administrator account on the server; an `anterior`
version in `estado.json`.

1. Double-click `C:\Ratio\voltar-versao.bat` and type `S`. Or, without the question:
   ```powershell
   C:\Ratio\voltar-versao.ps1 -Sim
   ```
   Expected output: the 4 steps and `RATIO DE VOLTA NA VERSAO vX.Y.Z`.

**How to check:** `estado.json` with the slots swapped and the signals in
[How to tell it is working](#how-to-tell-it-is-working).

**How to undo:** run it again; it goes back to the other version. The database does not roll back.

### Recover an API that does not start

**When:** the site answers, but `/api/...` returns 502 or `/health/ready` returns 503.

**Before you start:** the client's IT, with an administrator account on the server.

1. See which slot is active:
   ```powershell
   Get-Content C:\Ratio\estado.json
   ```
2. See the services:
   ```powershell
   Get-Service RatioApi-A, RatioApi-B
   ```
3. Read the end of the active slot's log, `C:\ProgramData\Ratio\logs\ratio-<slot>-<date>.log`.
4. If it is the database (`/health/ready` with `banco inacessível`), fix the connection:
   ```
   instalar-ratio.bat -ReconfigurarBanco -Reinstalar
   ```
5. If it is the version, [roll back to the previous one](#roll-back-to-the-previous-version).
6. To just start the service by hand:
   ```powershell
   Start-Service RatioApi-<slot>
   ```

**How to check:** see [How to tell it is working](#how-to-tell-it-is-working).

**How to undo:** not applicable; no step changes the live version, except the roll back.

### Install the monitoring after the first deploy

**When:** after the first installation. [DVP-68](https://github.com/Concord-API/API-5/issues/380) is
still open: see what is missing in [Carrying on](#carrying-on). How the scripts work belongs to the
[Monitoring](../monitoring/README.md) front.

**Before you start:** the team downloads the artifacts on the secondary machine. The client's IT
installs on the server with an administrator account, because the scripts install services and
MSIs. PostgreSQL has to be running as a service on the server.

1. On the secondary machine, the team downloads the items in `artifacts.json`:
   ```powershell
   .\Get-ObservabilityArtifacts.ps1 -Destination <folder>
   ```
2. The team takes the `observability` folder and the artifacts to the server's input folder.
3. On the server, the IT installs. The script asks for the Grafana admin password on the spot:
   ```powershell
   .\Install-Observability.ps1 -ArtifactsPath <folder>
   ```
4. Turns on the PostgreSQL monitoring. The script asks for the `postgres` password on the spot and
   requires the `Alloy` service:
   ```powershell
   .\Initialize-PostgresMonitoring.ps1 -PostgresBin <...\bin> -PostgresService <postgres service>
   ```
5. Turns on the API telemetry. **Until DVP-68 is done**, set
   `OpenTelemetry__Endpoint=http://127.0.0.1:4317` in the variables (`Environment`) of `RatioApi-A`
   and `RatioApi-B` and restart the active service. This value is lost on the next switch, because
   the installer and the roll back rewrite the `Environment` (see
   [Configuration outside the package](#configuration-outside-the-package)); repeat the step after
   each installation and each roll back.

   With DVP-68, this step goes away: `Install-Observability.ps1` writes the address to
   `HKLM\SOFTWARE\Ratio`, and the installer puts it on both slots. If Ratio is already live when the
   monitoring is installed, the telemetry turns on with the next installation. To turn it on right
   away, run `instalar-ratio.bat -Reinstalar`, which switches slots without stopping the site.

**How to check:**

- the `ratio-prometheus`, `ratio-loki`, `ratio-tempo`, `Alloy` and `Grafana` services running;
- `Install-Observability.ps1` waits for `127.0.0.1:9090/-/ready`, `:3100/ready`, `:3200/ready`,
  `:12345/-/ready` and `:3000/api/health`;
- the dashboards with data from the API and from PostgreSQL.

**How to undo:** belongs to the [Monitoring](../monitoring/README.md) front.

## How to tell it is working

- `http://<server>/` returns 200 with the page, and so does `http://<server>/tema/1`, which proves
  the `Ratio SPA` rule works.
- `http://<server>/health` returns 200 with the text `Saudável`.
- `http://<server>/health/ready` returns:
  - 200 `{"status":"Pronto","lastExtractionAt":...}` when everything is fine;
  - 503 with `reason` `sem carga publicada` (missing load) or `banco inacessível`.
- `http://<server>/api/themes?q=dano` returns 200.
- `Get-Service RatioApi-A, RatioApi-B`: the `ativo` slot in `estado.json` is `Running` and
  automatic, and the other is `Stopped`.
- `Get-Website Ratio`: `Started`, with `physicalPath` equal to `<active folder>\web`.
- From the workstations, ports 5001, 5002 and 5432 do not answer. Step 8 of the installation checks
  the API ones (5001 and 5002) and shows `a API so aceita conexoes do proprio servidor`; 5432 belongs
  to the client's database and the installer does not check it.
- Logs: `instalacao-*.log` ends with `NO AR`, and `ratio-<slot>-*.log` has no new `ERR`.

**Availability test used in the validation:** `GET /` and `GET /api/themes?q=dano` every 200 ms,
from another machine, during the installation or the roll back.

- 10/22 and 10/23/2026: 0 failures in every switch.
- 11/26/2026: `v2.6.0` → `v3.0.0` → back, 410 rounds and 0 failures.

## Known issues

### On the server

| Symptom | Cause | What to do |
| --- | --- | --- |
| `502` on `/api/...` | the active slot's service is stopped | check the slot in `estado.json`, read `ratio-<slot>-*.log` and run `Start-Service` |
| `404` when reloading `/tema/123` | the `web.config` is missing in the active `web\` or URL Rewrite is not installed | run the installer with `-Reinstalar` |
| `/health/ready` 503 `sem carga publicada` | the `dw` is empty | [apply the load](#apply-a-new-dw-load) |
| `/health/ready` 503 `banco inacessível` | the database is down or the credential is wrong | `-ReconfigurarBanco` |
| With the database empty, each `/health/ready` logs `ERR` with a stack trace ("theme_strength não foi preenchida") | the API's behavior with no load | ignore it until the load; the fix belongs to the backend |
| The API does not start: "Your Windows doesn't fully support CET" | .NET 10 on a Windows Server 2022 without updates (seen on the monitoring VM) | install the cumulative updates (it worked with build 20348.5622) |
| Page without styles (plain HTML) | a browser older than 111, such as the Edge 86 on the Windows Server 2022 ISO | Edge or Chrome 111 or newer; on the server, the installer installs the MSI |
| A service that did not start (corrupted DLL) gave a raw `Start-Service` error | — | already fixed: a clear message and rollback of the slot |
| A failure in the new version left the kept slot pointing to the broken version | — | already fixed: the installer returns the slot, and `voltar-versao` always repoints before starting |
| Reinstalling the same version as the kept one overwrote its folder | — | already fixed: unique `<version>-<slot>-<date>` folder |
| A broken `web.config` detected only after the switch (about 7 s of 500) | — | already fixed: rehearsal on `Ratio-previa` |
| Alloy probes `http://127.0.0.1:5000/health` and `/health/ready` | `config.alloy` assumes port 5000, and in the slots the API is on 5001 or 5002 | not fixed yet (see [Carrying on](#carrying-on)) |
| The monitoring does not show the state of the `RatioApi-A` and `RatioApi-B` services | the `config.alloy` service filter (`ratio-.*\|postgresql.*\|...`) does not match `RatioApi-` | not fixed yet (see [Carrying on](#carrying-on)) |
| The API telemetry stops arriving after an installation or a roll back | `Configurar-Servico` rewrites the `Environment` without `OpenTelemetry__Endpoint` | set it again on both services; the fix is in DVP-68 |
| The API zip carries a `web.config` that is not used | generated by `dotnet publish` | ignore it |
| The API responses go out with `X-Powered-By: ARR/3.0` | ARR adds the header | not fixed yet |

### On the homologation VM

| Symptom | Cause | What to do |
| --- | --- | --- |
| The VM hangs at boot with UEFI (`DXE_AP`) | VirtualBox on top of Hyper-V (Docker or WSL turned on) | use BIOS firmware |
| A snapshot with the VM running crashes it (Guru Meditation) | VirtualBox on top of Hyper-V | take snapshots only with the VM turned off |
| The VM sometimes hangs or becomes "unresponsive" | VirtualBox on top of Hyper-V | turn it off and on |
| The unattended install fails with "cannot find the Microsoft Software License Terms" | empty `<ProductKey>` on the evaluation ISO | use the answer file without that block |
| `initdb` without permission on the data folder | `initdb` drops the administrator privileges | grant the permission beforehand; only on the VM, because at the client the database is theirs |
| Edge 86 does not update through `MicrosoftEdgeUpdate` | it runs outside the user's session | install the official MSI with `msiexec /i ... /qn` |
| Bridged networking on the Wi-Fi card did not give the VM a reachable IP | VirtualBox with Wi-Fi | host-only network with a fixed IP (done on 11/26/2026) |
| The full `load-20261025-V030` load did not finish on 11/26/2026: after about 50 min, the `VBoxManage guestcontrol` session running `psql` dropped and the database ended up empty (the transaction rolled back) | the remote session dropping. It was not proven that the VM's 2 vCPU and 6 GB are too little. `ratio-load.sql` is 2.5 GB and `fact_case_event` has 8,130,570 rows | run the load with `psql` directly on the VM, not through a remote session (see [Carrying on](#carrying-on)) |

## Carrying on

**Left halfway:**

- **[DVP-68](https://github.com/Concord-API/API-5/issues/380) open.** Already done: the
  observability scripts exist and Grafana answers at `127.0.0.1:3000/monitoramento/`
  ([API5-Backend#183](https://github.com/Concord-API/API5-Backend/pull/183)). Missing, in a single PR
  in API5-Backend, made by `IsaacOliveiraSouza` and reviewed by `thiagosabreu`:
  1. in the deploy, `Configurar-Servico`
     ([`ratio-comum.ps1`](https://github.com/Concord-API/API5-Backend/blob/main/deploy/ratio-comum.ps1))
     including `OpenTelemetry__Endpoint` on both slots when the value exists in
     `HKLM\SOFTWARE\Ratio`. Today the value set by hand is lost on the next switch;
  2. in the deploy, step 5 of `instalar-ratio.ps1` creating, when missing, the `/monitoramento/` →
     `http://127.0.0.1:3000/monitoramento{R:1}` rule in IIS `globalRules` and installing the
     `Web-WebSockets` feature, which Grafana Live uses (see
     [Configure IIS for Grafana](../monitoring/README.md#configure-iis-for-grafana));
  3. in the observability, `Install-Observability.ps1` writing the address to the registry (the
     `HKLM\SOFTWARE\Ratio` key is administrators only, and the script already runs with the IT's
     administrator), removing the message that asks for the variable by hand and cleaning IIS logs
     older than 15 days, the same retention as Loki and Tempo;
  4. in the observability, `config.alloy` probing `http://127.0.0.1/health` and `/health/ready`
     (port 80 always points to the active slot) and including `RatioApi-.*` in the service filter;
  5. the link in `deploy/README.md` to this doc and the `<read-only-user>` in
     `appsettings.Production.example.json`, which should be the database owner;
  6. checking on the VM from the repository's `deploy/` folder: install, roll back and the
     availability test with 0 failures; the services and the dashboards with data; Grafana under
     `/monitoramento/`; the telemetry still arriving after the installation and the roll back. This
     test also meets the Verifies of [DVP-88](https://github.com/Concord-API/API-5/issues/449): the
     scripts in the repository are the ones tested on the VM, and the only commit after them,
     [`071228e`](https://github.com/Concord-API/API5-Backend/commit/071228e625633dc1cbb00a351a0ae3a1b7b60320),
     only changes two messages, but no one has installed from the `deploy/` folder yet.
- **Running without administrator.** Today the scripts require local administrator. What is missing
  is in [Running without administrator](#running-without-administrator).
- **The `dw` load is manual** and stays outside the installer. No full load has been taken to the
  end: a run on the VM, with `psql` directly, measuring the time and the machine usage, is still
  missing.
- **[DVP-13](https://github.com/Concord-API/API-5/issues/182) without a record.** The issue was
  closed by `victorgsnogueira`, but there is no record of where the "empty database → API migrates →
  `psql -f` → `/health/ready` ready" rehearsal was done, nor with which load.
- **Tasks closed with a scope different from their text:**
  - DVP-10 and DVP-11 talk about triggering by release and secrets; what was delivered is the two
    `.bat` files (see [Decisions](#delivery-through-two-bat-files-triggered-by-people-dvp-10));
  - DVP-09 asks for team access to the VM through Tailscale and the .NET 10 runtime. Tailscale was
    not used: the VM is reached locally, through the VirtualBox network. The runtime is not needed,
    because the Backend's `release.yml` publishes the API with `--self-contained true` for
    `win-x64`, with the runtime inside the zip. The criterion used to close it was the VM with
    Windows Server 2022, IIS and PostgreSQL 16 working, which is what the application needs on the
    server.

**Accepted limitations:**

- HTTP on port 80, without a certificate: the certificate is internal to the client.
- The rollback does not restore the database.
- The 10 s wait before turning off the old version cuts requests longer than that.
- The database password sits in the services' `Environment`.
- The Edge MSI gets old inside the package.

**Suggested improvements:**

- The CI building the version package (scripts, zips and `.sha256`) as an artifact.
- `enviar-ratio.bat` carrying the load zip, and the installer applying it with `psql` when there is a
  `ratio-load-*.zip` in the folder.
- Automatic rollback driven by the monitoring: `voltar-versao.ps1 -Sim` already exits with 0 or 1;
  the rule for when to call it is missing.
- Removing the `web.config` from the frontend zip, or making it the template, because today it is
  overwritten.

**Not defined yet:**

- The minimum CPU and memory of the client's server. The installer only checks Windows Server 2019
  or newer and 5 GB free on `C:`. The proposal, not yet measured, is 4 vCPU and 16 GB, with
  PostgreSQL on the same machine; it is only confirmed with a full load taken to the end.

**Access for whoever takes over:**

- The `ratio-ws` VM files or the `demo-ratio.7z` package, with `senhas-da-vm.txt`.
- Read access to the releases of the three code repositories (they are public) and `gh`.
- The secondary machine, on the client's network, with the `ratio-envio` account.
- No access to the client's server: there, their IT runs everything.

### Running without administrator

A survey made by reading the code; **not tested** with an account without administrator.

Today `instalar-ratio.bat` and `voltar-versao.bat` ask for elevation (`Start-Process ... -Verb RunAs`),
and `ratio-comum.ps1` stops with `execute como administrador` if the account is not an
administrator. The goal is for the client's IT to use the administrator account only for the
**one-time preparation** and the monitoring, and to run the **updates and the roll back** with the
`ratio-operador` account, with limited access (see [Who runs what](#who-runs-what)).

**One-time preparation, administrator only:**

| Operation | Where in the script | Why it needs administrator |
| --- | --- | --- |
| Install the IIS features | `Install-WindowsFeature` (step 5) | installs a Windows feature |
| Install URL Rewrite, ARR and Edge | `Instalar-Msi`, with `msiexec /i ... /qn` (steps 2 and 5) | per-machine MSI |
| Turn on the ARR proxy, create the pool and the `Ratio` site and stop the `Default Web Site` | `appcmd set config ... /commit:apphost`, `New-WebAppPool`, `New-Website` and `Set-ItemProperty "IIS:\Sites\Default Web Site"` | writes `applicationHost.config` |
| Open port 80 | `Enable-NetFirewallRule -Name IIS-WebServerRole-HTTP-In-TCP` | firewall rule |
| Create the `RatioApi-A` and `RatioApi-B` services | `sc.exe create`, `sc.exe failure` and `sc.exe description` (`Configurar-Servico`) | creates a Windows service |
| Create `HKLM\SOFTWARE\Ratio` and write `ConexaoBanco` with restricted access | `Salvar-Conexao` (`Set-ItemProperty`, `Set-Acl`) | writes to `HKLM` |
| Create `C:\Ratio`, `C:\Ratio\versoes` and `C:\ProgramData\Ratio\logs` | `Iniciar-Log` | writes to the root of `C:` and to `ProgramData` |
| Give the `ratio-operador` account the access in the next table | — | changes permissions on services, registry and folders |

**What the `ratio-operador` account needs on each update and roll back:**

| Operation | Minimum access | How to grant it (administrator, once) |
| --- | --- | --- |
| Log on to the server | local logon or RDP | `Remote Desktop Users` group, if through RDP |
| Read the input folder (step 3) | read on `C:\RatioEntrada` | `icacls C:\RatioEntrada /grant "ratio-operador:(OI)(CI)RX"` |
| Create the version folder, extract, generate the `web.config`, delete an old version, write `estado.json` and copy `voltar-versao.*` and `ratio-comum.ps1` (steps 6 and 7) | modify on `C:\Ratio` | `icacls C:\Ratio /grant "ratio-operador:(OI)(CI)M"` |
| Write the log (`Start-Transcript`) | modify on `C:\ProgramData\Ratio\logs` | `icacls C:\ProgramData\Ratio\logs /grant "ratio-operador:(OI)(CI)M"` |
| Give the service read access to the new folder (`icacls ... "NT SERVICE\<service>:(OI)(CI)RX"`) | change permissions, which "modify" does not include | avoid it: grant once, with inheritance, `RX` to both services on `C:\Ratio\versoes` and `M` on `C:\ProgramData\Ratio\logs`, and remove that `icacls` from the script |
| Read the database connection (`Ler-Conexao`) | read on `HKLM\SOFTWARE\Ratio` | regedit → Permissions → `ratio-operador`: Read. Writing (`-ReconfigurarBanco`) stays with the administrator |
| Write the connection (`Salvar-Conexao`, with `Set-Acl`), which step 7 does **on every installation** | change the key's permissions, which only the administrator can | the script should only write when the connection changes |
| Point the service to the new folder, change its start type, start and stop it (`sc.exe config`, `Start-Service`, `Stop-Service`) | query, start, stop and change the configuration of `RatioApi-A` and `RatioApi-B` | start from `sc.exe sdshow RatioApi-A` and run `sc.exe sdset RatioApi-A "<current SDDL + (A;;CCLCSWRPWPDTLOCRRCDC;;;<SID of ratio-operador>)>"`; the same on `RatioApi-B`. `sdset` replaces the whole descriptor |
| Write the service variables (`Environment`) | set and query value on `HKLM\SYSTEM\CurrentControlSet\Services\RatioApi-A` and `-B` | regedit → Permissions → `ratio-operador`: Set Value and Query Value |
| Switch the site folder and create and delete `Ratio-previa` (`Set-ItemProperty`, `New-Website`, `Remove-Website`) | write to `applicationHost.config`, which in practice is administrator | change the design (below) |
| Turn on the proxy, stop the `Default Web Site` and open the firewall (step 5 does it **on every run**) | administrator | the script should only do it when missing, on the first installation |
| Install Edge (step 2) | administrator | once the preparation is done, it does not run |
| Check the API ports (`Get-NetTCPConnection`) and the database with `psql` | no extra access | — |

**Design change to avoid writing to IIS** (proposal, not implemented):

- the `Ratio` site points permanently to `C:\Ratio\atual\web`;
- `Ratio-previa` is created once, at `127.0.0.1:8090`, pointing to `C:\Ratio\previa\web`;
- `atual` and `previa` are folder junctions (`mklink /J`), which a regular account creates and
  switches with "modify" on `C:\Ratio`;
- switching versions becomes switching the junction, without touching the IIS configuration.

**What is missing in the script:**

1. requiring administrator only on the first installation, not on updates or the roll back;
2. running step 5, the `Default Web Site` and the firewall only when something is missing, and
   `Salvar-Conexao` only when the connection changes;
3. replacing the `icacls` calls with inherited permissions;
4. replacing the `physicalPath` and `New-Website` with the junctions;
5. a script that grants the access in the table above;
6. testing with an account without administrator, including whether `Get-Website` works without
   administrator (it may need read access to `%windir%\System32\inetsrv\config`) and whether the
   proposed SDDL is enough.

## References

**Tasks and PRs:**

| Task | Done by | PRs |
| --- | --- | --- |
| [DVP-09](https://github.com/Concord-API/API-5/issues/256) Create and configure the test virtual machine with every dependency the application needs | `IsaacOliveiraSouza` | no PR: the VM lives outside any repository |
| [DVP-10](https://github.com/Concord-API/API-5/issues/255) Deploy every release to the test virtual machine automatically | `IsaacOliveiraSouza` | no PR at the time: the scripts came into the repository later, in DVP-88 |
| [DVP-11](https://github.com/Concord-API/API-5/issues/257) Document the automated deploy | `IsaacOliveiraSouza` | no PR: the guide stayed outside any repository, and this doc is the official version |
| [DVP-13](https://github.com/Concord-API/API-5/issues/182) Run the API on the homologation server so it creates the schema and the team loads the data file | `IsaacOliveiraSouza` and `victorgsnogueira` | no PR |
| [DVP-68](https://github.com/Concord-API/API-5/issues/380) Install the monitoring on the server after the first deploy | `IsaacOliveiraSouza` | open |
| [DVP-88](https://github.com/Concord-API/API-5/issues/449) Version the deploy scripts in the API5-Backend repository | `IsaacOliveiraSouza` | [API5-Backend#209](https://github.com/Concord-API/API5-Backend/pull/209) and [API5-Backend#210](https://github.com/Concord-API/API5-Backend/pull/210) |

**PRs from other fronts that the deploy uses:**

- [API5-Frontend#58](https://github.com/Concord-API/API5-Frontend/pull/58): the IIS `web.config` in
  the frontend.
- [API5-Backend#123](https://github.com/Concord-API/API5-Backend/pull/123): the observability
  install script.
- [API5-Backend#147](https://github.com/Concord-API/API5-Backend/pull/147): the API logs outside the
  Event Log, with the API as a Windows service.
- [API5-Backend#183](https://github.com/Concord-API/API5-Backend/pull/183): Grafana under
  `/monitoramento/`.

**Tools and versions:**

- Windows Server 2022 Standard Evaluation (Desktop Experience) and IIS 10.
- [URL Rewrite 2.1](https://learn.microsoft.com/iis/extensions/url-rewrite-module/) —
  [MSI](https://download.microsoft.com/download/1/2/8/128E2E22-C1B9-44A4-BE2A-5859ED1D4592/rewrite_amd64_en-US.msi).
- [Application Request Routing 3.0](https://learn.microsoft.com/iis/extensions/planning-for-arr/) —
  [MSI](https://download.microsoft.com/download/E/9/8/E9849D6A-020E-47E4-9FD0-A023E99B54EB/requestRouter_amd64.msi).
- Microsoft Edge Enterprise 155 — [MSI](https://go.microsoft.com/fwlink/?LinkID=2093437).
- [PostgreSQL 16](https://www.postgresql.org/docs/16/) (16.14 on the VM).
- .NET SDK 10.0.401 (the Backend's `global.json`), published self-contained for `win-x64`;
  [ASP.NET Core as a Windows service](https://learn.microsoft.com/aspnet/core/host-and-deploy/windows-service).
- [`sc.exe config`](https://learn.microsoft.com/windows-server/administration/windows-commands/sc-config).
- VirtualBox 7.2.22.
- Observability (`artifacts.json`): Prometheus 3.15.0, Loki 3.7.8, Tempo 3.1.1, Alloy 1.20.1,
  Grafana 13.2.3 and WinSW 2.12.0.

**Docs of the other fronts:** [CI](../ci/README.md), where the
[Backend and Frontend release](../ci/README.md#backend-and-frontend-release) and the
[load release](../ci/README.md#load-release-pipeline) are; [Monitoring](../monitoring/README.md),
which owns the observability scripts.
