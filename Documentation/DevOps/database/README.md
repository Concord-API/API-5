# Database

The Database front makes sure the PostgreSQL schema evolves in a controlled way, without breaking
the database already running at the client: every change goes in through a new, versioned and tested
migration, and the Pipeline load only goes into a database with the same schema version it was
generated for. The database tests run on every PR and prove it.

See the portuguese(br) version [here](../../pt_br/DevOps/database/README.md).

| | |
| --- | --- |
| Built by | `JoaoBaranov` |
| Repositories | [API5-Backend](https://github.com/Concord-API/API5-Backend): migrations in [`Ratio/Ratio.Infrastructure/Migrations/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure/Migrations) and tests in [`Ratio/Ratio.Infrastructure.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure.Tests); [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline): schema fixture in [`tests/fixtures/dw_schema.sql`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/fixtures/dw_schema.sql) and drift check in [`scripts/check_schema_drift.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/scripts/check_schema_drift.py) |
| Tasks | [DVP-15](https://github.com/Concord-API/API-5/issues/258), [DVP-16](https://github.com/Concord-API/API-5/issues/259), [DVP-61](https://github.com/Concord-API/API-5/issues/372), [DVP-62](https://github.com/Concord-API/API-5/issues/373), [DVP-63](https://github.com/Concord-API/API-5/issues/374), [DVP-66](https://github.com/Concord-API/API-5/issues/377), [DVP-67](https://github.com/Concord-API/API-5/issues/379) |
| Updated on | Dec 4, 2026 |

## Overview

Ratio's database is a PostgreSQL 16 with a dimensional schema, `dw`. Three repositories touch it,
each with its own role:

- **API5-Backend:** the source of truth for the schema. The migrations live in the API code, and the
  API applies the missing ones every time it starts.
- **API5-Pipeline:** builds the data in its own load database and generates a load file that
  replaces the whole content of `dw` at the destination. It does not change the schema: it uses a
  copy of it, the `tests/fixtures/dw_schema.sql` fixture, in the tests.
- **API5-Frontend:** does not access the database. It only talks to the API.

What the front guarantees, and where:

1. **Safe migrations (DVP-15, DVP-61 and DVP-66):** the `Ratio.Infrastructure.Tests` tests apply the
   migrations to an empty database and to a database that already has data, and block repeated
   versions. They run in the `Database checks` job, required to merge into `us*`.
2. **A load that does not leave the database half done (DVP-62):** a Pipeline test proves that a
   load failing after the `TRUNCATE` leaves the previous data intact.
3. **Fixture aligned with the migrations (DVP-63 and DVP-67):** the `Pipeline compatibility` job
   lets the API migrate an empty database and compares the generated schema with the fixture.
4. **Rules for whoever changes the database and for whoever operates at the client:** the change
   process, the backup and the recovery, in this doc.

Who the front talks to:

- **[CI](../ci/README.md) (`victorgsnogueira`):** owns the workflows. The `Database checks` job was
  created by this front (DVP-15), and `Pipeline compatibility` got the drift check (DVP-63). Building
  and publishing the load belong to CI.
- **[Deploy](../deploy/README.md) (`IsaacOliveiraSouza`):** installs the API on the client's server,
  and the API migrates the database on startup. Preparing the database and loading `dw` are in the
  Deploy doc.
- **[Tests](../tests/README.md) (`vp-p`):** the API tests against the database
  (`Ratio.Api.IntegrationTests`) run in the same `Database checks` job, after this front's tests.
- **ETL:** the dimensional model, the load integrity checks and the load file format are in the
  [ETL documentation](../../Data/etl-documentation.md).

What breaks if the front stops:

- A migration that breaks a database with data, or that repeats a version, is no longer caught in
  the PR.
- The Pipeline starts testing against an old copy of the schema, and the load may fail only at the
  client.
- The client is left with no database backup and recovery procedure.

## What exists

### Database and schemas

| Item | Where it lives | What it is for |
| --- | --- | --- |
| PostgreSQL 16 | the client's database server; a container in the tests and in CI | the database engine. The API and the search use the `unaccent` and `pg_trgm` extensions and the ICU `pt-BR` collation |
| `dw` schema | the client's database and the team's load database | dimensional model that the API reads and the load replaces. On `main`: 24 tables and 11 materialized views, described in the [ETL destination model](../../Data/etl-documentation.md#destination-model) |
| `migrations` schema, `schema_versions` table | the client's database and the team's load database | DbUp journal: one row per applied script. The load's version guard reads from here |
| `raw`, `staging` and `etl` schemas | only in the team's load database | Pipeline work. They do not go to the client |

### Migrations and tests in the Backend

| Item | Where it lives | What it is for |
| --- | --- | --- |
| Migration scripts | [`Ratio/Ratio.Infrastructure/Migrations/Scripts/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure/Migrations/Scripts) | one `VNNN__description.sql` file per change, embedded in the API DLL. On `main`: from `V001` to `V030`, with two `V006`, 31 scripts |
| `DatabaseMigrator` | [`Migrations/DatabaseMigrator.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Infrastructure/Migrations/DatabaseMigrator.cs) | applies the pending scripts with DbUp, one per transaction, under a PostgreSQL advisory lock. Fails with `A migration <script> falhou.` |
| `DatabaseMigrationService` | [`Ratio.Api/Hosting/DatabaseMigrationService.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api/Hosting/DatabaseMigrationService.cs) | runs `DatabaseMigrator` when the API starts. If it fails, the API does not start |
| `Ratio.Infrastructure.Tests` | [`Ratio/Ratio.Infrastructure.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure.Tests) | database tests against a disposable PostgreSQL 16: migrations, constraints, functions, views and readers |
| `PostgresFixture` | [`Ratio.Infrastructure.Tests/PostgresFixture.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Infrastructure.Tests/PostgresFixture.cs) | starts the `postgres:16` container with ICU `pt-BR`, `unaccent` and `pg_trgm`, and creates a new database per test |
| `DatabaseMigratorTests` | [`Migrations/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure.Tests/Migrations) | empty database, exact list of scripts, tables and views, a unique index on every materialized view, a second run with nothing to apply, two instances at the same time and the database down |
| `IncrementalUpgradeTests` (DVP-61) | same folder | migrates up to `V027`, inserts data, runs `DatabaseMigrator` and checks that only the pending scripts ran and that the data stayed |
| `MigrationVersionTests` (DVP-66) | same folder | fails if a repeated version shows up other than `V006`, and proves that a database with only the first `V006` in the journal gets the second one |
| `DwSchemaConstraintsTests` | same folder | the `dw` constraints reject what they should: a repeated event, a theme with a repeated key, strength weights that do not add up to 1 and others |
| `Database checks` job (DVP-15) | [`API5-Backend/.github/workflows/ci.yml`](https://github.com/Concord-API/API5-Backend/blob/main/.github/workflows/ci.yml) | runs `Ratio.Infrastructure.Tests` and then `Ratio.Api.IntegrationTests`. Required by the `us*` ruleset |
| `backend-database-test-results-<sha>` artifact | `Backend CI` | `.trx` and coverage of both projects, kept for 14 days |

### Fixture and tests in the Pipeline

| Item | Where it lives | What it is for |
| --- | --- | --- |
| `dw_schema.sql` | [`tests/fixtures/dw_schema.sql`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/fixtures/dw_schema.sql) | copy of the `dw` schema (output of `pg_dump --schema-only`) that the Pipeline tests load into a disposable PostgreSQL |
| `refresh_test_schema.py` | [`scripts/refresh_test_schema.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/scripts/refresh_test_schema.py) | rewrites the fixture from a database migrated by the API |
| `check_schema_drift.py` (DVP-63 and DVP-67) | [`scripts/check_schema_drift.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/scripts/check_schema_drift.py) | compares the fixture with the schema of a database migrated by the API. Ignores the `pg_attver` metadata (DVP-67) |
| `test_schema_drift.py` | [`tests/test_schema_drift.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/test_schema_drift.py) | tests the comparison: equal schemas, a changed object and a different `pg_attver` |
| `test_load_failure_rollback.py` (DVP-62) | [`tests/test_load_failure_rollback.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/test_load_failure_rollback.py) | builds a load that passes the version guard, runs the `TRUNCATE` and fails on the insert, and checks that the previous data is unchanged |
| `test_load_file.py` | [`tests/test_load_file.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/test_load_file.py) | order of the load file, version guard and order of the views' `REFRESH` |
| `Check the pipeline schema fixture` step | [`API5-Pipeline/.github/workflows/ci.yml`](https://github.com/Concord-API/API5-Pipeline/blob/main/.github/workflows/ci.yml), `Pipeline compatibility` job | runs `check_schema_drift.py` against a database that the API of the same branch (or of `main`) has just migrated |

### Secrets and variables

- **Secrets:** no database secret in CI. The CI databases are disposable containers.
- **API:** the `ConnectionStrings:Ratio` connection string. On the client's server, it lives in the
  Windows registry, written by the installer (see [Deploy](../deploy/README.md)).
- **Pipeline:** `DATABASE_URL` (the team's load database) and `LOAD_FILE_PATH` (where to write the
  load file), in the `.env` of whoever runs it.

## How it works

### The API migrates the database on startup

1. `DatabaseMigrationService` calls `DatabaseMigrator` before the API accepts requests.
2. `DatabaseMigrator` takes the PostgreSQL advisory lock. If two instances start together (the two
   Deploy slots, for example), the second waits for the first to finish.
3. It creates the `migrations` schema, if it does not exist, and DbUp compares the scripts embedded
   in the DLL with the `migrations.schema_versions` journal.
4. It applies only the scripts that are not in the journal, in name order, each in its own
   transaction.
5. If a script fails, its transaction is rolled back, the API logs `A migration <script> falhou.`
   and does not start. The previous scripts stay applied.

DbUp identifies a script by its **full name**, not by its number. That is why the two `V006` live
together (DVP-66), and why renaming a script that was already applied makes DbUp apply it again.

### The load goes on top of a database with data

The Pipeline load file is a single transaction: `BEGIN`, version guard, `TRUNCATE` of every `dw`
table, data, views' `REFRESH` and `COMMIT` (details in
[Applying a load](../../Data/etl-documentation.md#applying-a-load)).

- **Version guard:** compares the highest script name in the journal with the version the load was
  generated for. If the database was never migrated by the API, or the version is a different one,
  the load stops before the `TRUNCATE`.
- **Failure after the `TRUNCATE`:** PostgreSQL rolls back the whole transaction, and `dw` stays as it
  was. That is what the DVP-62 test proves.

### A schema change, from the PR to the client

```mermaid
flowchart TD
    M[new VNNN migration in the Backend] --> T[database tests updated]
    T --> DC[Database checks on the PR to us*]
    DC --> MG[merge into us* and then main]
    MG --> F[Pipeline: fixture rewritten<br/>by refresh_test_schema.py]
    F --> PC[Pipeline compatibility: no drift]
    PC --> L[load release at the new version]
    MG --> R[API release]
    R --> I[install at the client:<br/>the API starts and applies the migration]
    I --> C[load of the same version, with psql]
    L --> C
```

### What the drift check compares

`check_schema_drift.py` does not compare the whole file. It takes only the lines that start with
`CREATE`, `ALTER TABLE ONLY` or `ADD CONSTRAINT`, drops the ones with `pg_attver` and compares the
two sorted lists.

- **It catches:** a table, view, materialized view, function, index, sequence or constraint that is
  added, removed, or changes its name or signature.
- **It does not catch:** a new column, a removed column or a change of type or `NOT NULL` in a table
  that already exists, and a change in the body of a view or a function. In the `pg_dump` output,
  those parts are on the lines below the `CREATE`, which the check does not read.

### Who can do what in the client's database

| Can | Cannot, outside a procedure agreed with the team |
| --- | --- |
| Query the data through Ratio | Give the API user's password to another application or connect the frontend directly to the database |
| Apply the official load of the same version as the API, with `psql` | Run a load of another version or one edited by hand |
| Take and keep the backup | Delete or edit `migrations.schema_versions` |
| Restore a backup, following this doc | Change tables, columns, constraints, views, functions or indexes directly in the database |
| Ask the team for a fix or a new load | Fix a number or a classification by hand |

An urgent fix directly in the database is an exception: a backup first, a script reviewed by the
team, a record of what was done and, if the structure changed, a migration afterwards that
reproduces the change.

## Decisions

### PostgreSQL 16, with `unaccent`, `pg_trgm` and ICU `pt-BR`

- **Context:** the theme search is in Portuguese, accent-insensitive and based on text similarity.
- **Alternatives:** not recorded.
- **Why:** the extensions and the collation solve the search inside the database, with no separate
  search service.
- **Consequences:** the client's database needs these extensions, and the tests use the same engine.
  The migrations use PostgreSQL-specific features (materialized views, SQL functions, advisory
  lock), so switching databases is not just switching the connection string.

### DbUp for the migrations, applied by the API itself

- **Context:** the database belongs to the client, and the update has to happen without a manual
  schema step.
- **Alternatives:** not recorded.
- **Why:** the scripts are plain SQL, versioned in the Backend and embedded in the DLL. The API
  applies what is missing on startup and records it in the journal, so installing the new version
  already updates the schema.
- **Consequences:** the API user needs to be able to create objects in the database (it is the
  owner, in the Deploy doc). There is no down migration: undoing is done with a new migration or
  with the backup.

### Testcontainers with PostgreSQL 16 in the database tests

- **Context:** testing migrations, constraints and functions requires the same engine as the
  client's.
- **Alternatives:** an in-memory database or a shared database.
- **Why:** an in-memory database has neither the extensions nor the collation, and a shared one
  mixes data between tests. The container starts clean and goes away at the end.
- **Consequences:** it needs Docker on the machine and on the runner. The image is `postgres:16`,
  with no pinned minor version.

### A job of its own for the database tests (DVP-15)

- **Context:** the tests that need PostgreSQL ran in the general job, along with the others.
- **Alternatives:** keeping everything in `Backend checks`.
- **Why:** separated, the two jobs run in parallel, and a database failure shows up with its own name
  on the PR.
- **Consequences:** `Database checks` is a required check on `us*`, and the coverage of both jobs is
  added up in Sonar.

### The repeated `V006` stays as it is (DVP-66)

- **Context:** `main` has `V006__order_theme_search_by_strength.sql` and `V006__search_synonyms.sql`,
  already applied to existing databases.
- **Alternatives:** renaming one of them.
- **Why:** DbUp stores the script name in the journal. Renaming would make the script run again on a
  database that already has it.
- **Consequences:** from now on, the rule is a unique number. `MigrationVersionTests` accepts only the
  repeated `V006` and fails with any other.

### Migrations only add (expand and contract)

- **Context:** in Deploy, the previous version of the API keeps running on the already migrated
  database, during the slot switch and after a rollback.
- **Alternatives:** does not apply.
- **Why:** if the migration removes or renames something, the previous version breaks.
- **Consequences:** removing or renaming a column or a table only in a later version, once no version
  in use depends on it.

### The schema comes from the Backend, and the Pipeline uses a tested copy

- **Context:** the Pipeline needs the `dw` schema in its tests, but cannot depend on the Backend to
  run `pytest`.
- **Alternatives:** the Pipeline creating its own schema.
- **Why:** a single source for the schema. The fixture is generated from a database migrated by the
  API, and the drift check warns when it falls behind.
- **Consequences:** every new migration requires the fixture to be rewritten in the Pipeline. The
  check only blocks the merge into the Pipeline's `main`: the `us*` ruleset requires only
  `Pipeline checks`.

### The load replaces the whole `dw`, in one transaction

- **Context:** the load is the published set, not an increment.
- **Alternatives:** row-by-row merge.
- **Why:** the database is always equal to a load release, and a failure does not leave half a set.
- **Consequences:** the load deletes what was in `dw`. Before a load, a backup.

### The false drift from `pg_attver` is ignored (DVP-67)

- **Context:** the dump had lines with `pg_attver`, internal metadata that changes from one database
  to another, and the check reported drift with no real change.
- **Alternatives:** none.
- **Why:** it is internal metadata, not structure.
- **Consequences:** the lines with `pg_attver` are left out of the comparison, and a test makes sure
  of it.

## How to

### Create a new migration

**When:** any change to a `dw` table, column, constraint, index, function or view.

**Before you start:** a Backend task describing the change and a task branch created from `us*`;
the .NET SDK from `global.json` and Docker running.

1. Create the next free number in `Ratio/Ratio.Infrastructure/Migrations/Scripts/`, with three
   digits and an English name: `V031__short_description.sql`. Never repeat a number, never edit or
   rename a script that is already on `main`.
2. Follow the rules for the change:
   - **New column in a table with data:** no direct `NOT NULL`. Create it accepting null, fill it and
     only then add the `NOT NULL`, if needed.
   - **Remove or rename:** only in a later version, once no code, view, function or load uses the
     object (expand and contract).
   - **Change a type:** check first the values that do not convert and decide what to do with them.
   - **Validity rule:** put it in the database (`NOT NULL`, `CHECK`, `UNIQUE`, foreign key), not only
     in the application.
   - **New materialized view:** with a unique index, because `DatabaseMigratorTests` checks it. If it
     depends on another, the Pipeline already works out the `REFRESH` order.
3. Update the three tests that list the migrations:
   - `DatabaseMigratorTests`: the `Scripts` list and, if needed, `Tables` or `MaterializedViews`;
   - `IncrementalUpgradeTests`: the list of scripts applied after `V027`;
   - `MigrationVersionTests`: the journal total (31 on `main`; add one per new script).
4. Write a test for the new rule: what the database accepts and what it rejects. A red `test:`
   commit and then `feat:` with the migration.
5. Run the database tests on your own computer
   ([Run the database tests](#run-the-database-tests-on-your-own-computer)) and open the PR to
   `us*`.
6. After the merge, open the task to rewrite the Pipeline fixture and publish the load at the new
   version (model: DVP-86).

**How to check:** the `Database checks` check green on the PR.

**How to undo:** before it reaches any client, `git revert <sha>`. After that, with a new migration
that undoes the change: the one that already ran cannot be removed.

### Run the database tests on your own computer

**When:** before opening a PR that touches a migration, a reader or a constraint.

**Before you start:** the .NET SDK `10.0.401` and Docker running. The first time, Testcontainers
downloads the `postgres:16` image.

1. In the Backend `Ratio/` folder:
   ```
   dotnet test Ratio.Infrastructure.Tests/Ratio.Infrastructure.Tests.csproj -c Release
   ```
   Expected output: `Passed! - Failed: 0`, with 287 tests in the CI run of Dec 3, 2026.
2. Only the migration tests:
   ```
   dotnet test Ratio.Infrastructure.Tests/Ratio.Infrastructure.Tests.csproj -c Release --filter "FullyQualifiedName~Ratio.Infrastructure.Tests.Migrations"
   ```

**How to check:** exit code 0.

**How to undo:** nothing to undo: the containers are disposed of at the end.

### Refresh the Pipeline fixture after a new migration

**When:** a new migration reached the Backend's `main`, or the `Check the pipeline schema fixture`
step failed.

**Before you start:** the Pipeline cloned with Python 3.12 and `requirements.txt` installed; an
empty PostgreSQL 16 with `unaccent` and `pg_trgm`; and `pg_dump` 16 on the `PATH`.

1. Start the API of the new version against the empty database, so it applies the migrations.
2. In the Pipeline:
   ```
   python scripts/refresh_test_schema.py <dsn of the migrated database>
   ```
   Expected output: `test schema: .../tests/fixtures/dw_schema.sql`.
3. Check it:
   ```
   python -m scripts.check_schema_drift <dsn of the migrated database>
   ```
   Expected output: `schema fixture matches the migrated database`.
4. Run `pytest` and commit `chore: refresh the dw test schema ...` on a task branch.

**How to check:** `Pipeline compatibility` green on the PR.

**How to undo:** `git revert <sha>`.

### Change a column the load uses

**When:** the change hits a table that the Pipeline fills.

**Before you start:** the migration ready in the Backend ([Create a new migration](#create-a-new-migration)).

1. In the same sprint, open the Pipeline task to write the new column (or stop writing the old one).
2. Rewrite the fixture. Keep in mind that the drift check **does not report** a new or changed column
   in a table that already exists: the fixture has to be rewritten even with the check green.
3. Generate the load from the load database migrated by the new API and publish it at the new
   version.
4. At the client, the order is: install the new API (which migrates) and only then apply the load of
   the same version.

**How to check:** the new load goes into a database migrated by the new API, and `/health/ready`
answers 200.

**How to undo:** the previous load does not go into a database at a new version, because of the
version guard. To go back, use the backup taken before the install.

### Back up the database on the client's server

**When:** before installing a new version, before each load and on the routine the client sets.

**Before you start:** `pg_dump` of the same version as the server's PostgreSQL or newer (on Windows,
in `C:\Program Files\PostgreSQL\16\bin\`); the API user or another user with read access to the
whole database; disk space.

1. Generate the backup in the `pg_dump` format:
   ```
   pg_dump -h <database server> -U <API user> -d <database> -Fc -f ratio-YYYYMMDD.dump
   ```
   The password is asked on the spot. No output when it works.
2. Check that the file opens and lists the schemas:
   ```
   pg_restore -l ratio-YYYYMMDD.dump
   ```
   Expected output: among others, the `SCHEMA - dw` and `SCHEMA - migrations` lines.
3. Keep the file somewhere at the client, with restricted access. It holds Ratio's data: it does not
   go to a repository or outside the client.

**How to check:** step 2 lists the content. The real proof is restoring it into a test database (next
task).

**How to undo:** delete the file.

### Restore the database from a backup

**When:** the load or the new version left the database wrong and it cannot be fixed with a load or
a migration; or to test a backup.

**Before you start:** the backup; the PostgreSQL superuser (the client's DBA), because the backup
recreates the extensions; `pg_restore` of the same version as `pg_dump` or newer; and, to restore the
database in use, the `RatioApi-A` and `RatioApi-B` services stopped.

1. To test the backup, create a new database, with the same owner and the same collation as Ratio's
   database (the command is in *Prepare the database on a new server*, in the
   [Deploy](../deploy/README.md) doc), without creating the extensions: the backup creates them.
2. Restore as the superuser:
   ```
   pg_restore -h <database server> -U <superuser> -d <target database> --exit-on-error ratio-YYYYMMDD.dump
   ```
   To restore on top of the database in use, with the services stopped, add `--clean --if-exists`:
   it drops and recreates each object in the backup.
3. Check the schema version:
   ```sql
   SELECT max(scriptname) FROM migrations.schema_versions;
   ```
   Expected output: the last script of the API version that will run on this database.
4. Start the services and check `/health/ready`.

**How to check:** the version in step 3 matches the API's, `/health/ready` answers 200 and Ratio
shows the themes.

**How to undo:** restore again, from the previous backup.

This procedure was tested on Dec 4, 2026 on a PostgreSQL 16 in a container, with the fixture's `dw`
schema and a user who owns the database: the backup was taken with the API user and restored with
the superuser, into a new database and on top of the existing one, with the same tables, views,
functions, indexes, data and journal. Restoring with the API user fails with `must be owner of
extension pg_trgm`. It has not been done on Windows Server or on the homologation VM yet.

### Recover from a bad load

**When:** the load failed or went in with wrong data.

1. **The load failed** (`psql` exited with an error): nothing changed. The transaction was rolled
   back, even after the `TRUNCATE` (DVP-62). Read the error:
   - `O banco não foi migrado pela API`: start the API against this database first;
   - `Versão de schema diferente`: download the load of the same version as the running API;
   - anything else: keep the output and call the team. Do not run it again without understanding it.
2. **The load went in, but with wrong data:** apply the previous load, if it is of the same schema
   version. If it is not, restore the backup taken before the load.

**How to check:** `SELECT max(scriptname) FROM migrations.schema_versions;` equal to the load
version, and `/health/ready` with 200.

### Review a database change before the merge

**When:** when reviewing a PR that touches the database.

- The task says what changes, why and which objects are hit.
- The migration is new, with a unique number, and no old script was edited or renamed.
- Validity rules are in the database, with one test that accepts and another that rejects.
- The three tests that list the migrations were updated.
- Nothing was removed or renamed that the previous API version still uses.
- If the load is hit, the Pipeline task exists (fixture, load and publication).
- `Database checks` is green, with no test turned off.

## How to tell it is working

- **Backend:** `Database checks` green on PRs to `us*` and on `main`. In the `us0` run of Dec 3, 2026,
  `Ratio.Infrastructure.Tests` passed with 287 tests, in 1 min 18 s.
- **Pipeline:** `Pipeline checks` and `Pipeline compatibility` green. In the `main` run of Nov 23,
  2026, `pytest` passed with 524 tests, and the drift step printed `schema fixture matches the
  migrated database`.
- **At the client:**
  - the applied version: `SELECT max(scriptname) FROM migrations.schema_versions;`, equal to the last
    script of the installed API;
  - `/health/ready` with 200 and `status` "Pronto" after a load (503 with `sem carga publicada`
    before);
  - the `dw` counts equal to those in the `ratio-load.manifest.json` of the applied load, for example
    `SELECT count(*) FROM dw.fact_case_event;`;
  - a recent backup that was restored into a test database at least once.

## Known issues

| Symptom | Cause | What to do |
| --- | --- | --- |
| The API does not start and the log says `A migration <script> falhou.` | an error in the script or in the database (permission, missing extension) | read the error in the log, fix it with a new migration or fix the database. The previous scripts were already applied |
| `Database checks` red in `MigrationVersionTests`, `IncrementalUpgradeTests` or `DatabaseMigratorTests` right after a new migration | the three tests list the migrations and the journal total | update the lists and the total ([Create a new migration](#create-a-new-migration), step 3) |
| `Rejects_repeated_migration_versions` fails | repeated migration number | rename the new script (not applied anywhere yet) to the next free number |
| `Pipeline compatibility` red in `Check the pipeline schema fixture` | the fixture fell behind the migrations | [Refresh the Pipeline fixture](#refresh-the-pipeline-fixture-after-a-new-migration) |
| Drift reported with no real change | `pg_attver` metadata from `pg_dump` | already handled in DVP-67. If other metadata shows up, ignore it in `schema_signature` with a test, as in DVP-67 |
| The drift check passes, but the Pipeline tests break or the load fails at the client | a column changed in a table that already existed: the check does not read the columns | rewrite the fixture whenever there is a new migration, even with the check green |
| The load stops with `Versão de schema diferente` | load and API of different versions | use the load of the same version as the running API |
| `pg_restore` fails with `must be owner of extension pg_trgm` | restoring with the API user | restore with the superuser |

## Carrying on

**Left halfway:**

- **DVP-86 ([#442](https://github.com/Concord-API/API-5/issues/442), `victorgsnogueira`, Todo):**
  rewrite the fixture and publish the load at the new version. The Backend `us42` branch already has
  `V031`, `V032` and `V033`; the issue only mentions `V031` and `V032`.
- **Backup on Windows:** the backup and the recovery in this doc were tested only in a Linux
  container. It still has to be done on the homologation VM, with the Windows PostgreSQL.
- **DVP-64 ([#375](https://github.com/Concord-API/API-5/issues/375)):** the deployment, backup and
  recovery checklist was cancelled and became part of this doc and of the Deploy doc.

**Accepted limitations:**

- The drift check does not see columns or the body of views and functions (see
  [What the drift check compares](#what-the-drift-check-compares)).
- The drift check only blocks the merge into the Pipeline's `main`.
- There is no down migration. Undoing is done with a new migration or with a backup.
- The test image is `postgres:16`, with no pinned minor version.
- The load's version guard compares script names in alphabetical order: it works while the number
  has three digits (up to `V999`).

**Suggested improvements:**

- Compare the whole fixture in the drift check (every line, normalized), not just the `CREATE` lines.
- Require `Pipeline compatibility` in the Pipeline's `us*` ruleset too.
- Pin the test image to `postgres:16.15`, the same as `Acceptance`.
- A backup script in the Deploy package, with the routine the client sets.
- **Proposal by `JoaoBaranov` for Sprint 4, which did not become a task on the board:** inventory
  what is PostgreSQL-specific in the Backend and the Pipeline (extensions, functions, materialized
  views, `COPY`, `TRUNCATE`, `pg_dump`, Npgsql, DbUp), block in CI any new unregistered dependency
  and run a proof of the main flow on SQL Server, in case the client requires that database.

**Access for whoever takes over:**

- Write access to `API5-Backend` and `API5-Pipeline` (PRs to `us*`).
- Member of the `code-reviewers` team, to approve PRs to `main`.
- Docker on the machine, for the database tests.
- At the client: the contact of the DBA, who has the PostgreSQL superuser.

## References

**Tasks and PRs:**

| Task | PRs |
| --- | --- |
| [DVP-15](https://github.com/Concord-API/API-5/issues/258) Run the database checks in their own CI job | [Backend #83](https://github.com/Concord-API/API5-Backend/pull/83) |
| [DVP-16](https://github.com/Concord-API/API-5/issues/259) Document PostgreSQL 16, Testcontainers and DbUp in the database tests | no PR; the content is in [Decisions](#decisions) |
| [DVP-61](https://github.com/Concord-API/API-5/issues/372) Test an incremental upgrade of a database that already has data | [Backend #166](https://github.com/Concord-API/API5-Backend/pull/166) |
| [DVP-62](https://github.com/Concord-API/API-5/issues/373) Test that a load failing after the truncate leaves the previous data intact | [Pipeline #60](https://github.com/Concord-API/API5-Pipeline/pull/60) |
| [DVP-63](https://github.com/Concord-API/API-5/issues/374) Detect drift between the pipeline schema fixture and the backend migrations | [Pipeline #61](https://github.com/Concord-API/API5-Pipeline/pull/61) |
| [DVP-66](https://github.com/Concord-API/API-5/issues/377) Validate the migration tool against repeated versions | [Backend #167](https://github.com/Concord-API/API5-Backend/pull/167) |
| [DVP-67](https://github.com/Concord-API/API-5/issues/379) Fix false schema drift detection for PostgreSQL metadata | [Pipeline #64](https://github.com/Concord-API/API5-Pipeline/pull/64) |
| [DVP-64](https://github.com/Concord-API/API-5/issues/375) Write the database deployment, backup and recovery checklist for the client server | cancelled; the content is in this doc |

**Docs of the other fronts:** [CI](../ci/README.md), [Deploy](../deploy/README.md),
[Tests](../tests/README.md) and the [ETL documentation](../../Data/etl-documentation.md).

**Official documentation:**

- [PostgreSQL 16](https://www.postgresql.org/docs/16/): [`pg_dump`](https://www.postgresql.org/docs/16/app-pgdump.html),
  [`pg_restore`](https://www.postgresql.org/docs/16/app-pgrestore.html),
  [`unaccent`](https://www.postgresql.org/docs/16/unaccent.html),
  [`pg_trgm`](https://www.postgresql.org/docs/16/pgtrgm.html) and
  [advisory locks](https://www.postgresql.org/docs/16/explicit-locking.html#ADVISORY-LOCKS).
- [DbUp](https://dbup.readthedocs.io/) 6.1.2 (`dbup-postgresql`).
- [Npgsql](https://www.npgsql.org/doc/) 9.0.3 and [Dapper](https://github.com/DapperLib/Dapper) 2.1.35.
- [Testcontainers for .NET](https://dotnet.testcontainers.org/modules/postgres/) 4.7.0 and
  [Testcontainers for Python](https://testcontainers-python.readthedocs.io/).
- Python 3.12, [psycopg2](https://www.psycopg.org/docs/) and [pytest](https://docs.pytest.org/).
