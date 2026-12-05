# Banco de dados

A frente de BD cuida para que o schema do PostgreSQL evolua de forma controlada, sem quebrar o
banco que já está no cliente: cada mudança entra por uma migration nova, versionada e testada, e a
carga do Pipeline só entra num banco com a mesma versão de schema para a qual foi gerada. Os testes
de banco rodam a cada PR e provam isso.

Veja a versão em inglês [aqui](../../../DevOps/database/README.md).

| | |
| --- | --- |
| Construída por | `JoaoBaranov` |
| Repositórios | [API5-Backend](https://github.com/Concord-API/API5-Backend): migrations em [`Ratio/Ratio.Infrastructure/Migrations/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure/Migrations) e testes em [`Ratio/Ratio.Infrastructure.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure.Tests); [API5-Pipeline](https://github.com/Concord-API/API5-Pipeline): fixture do schema em [`tests/fixtures/dw_schema.sql`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/fixtures/dw_schema.sql) e check de drift em [`scripts/check_schema_drift.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/scripts/check_schema_drift.py) |
| Tasks | [DVP-15](https://github.com/Concord-API/API-5/issues/258), [DVP-16](https://github.com/Concord-API/API-5/issues/259), [DVP-61](https://github.com/Concord-API/API-5/issues/372), [DVP-62](https://github.com/Concord-API/API-5/issues/373), [DVP-63](https://github.com/Concord-API/API-5/issues/374), [DVP-66](https://github.com/Concord-API/API-5/issues/377), [DVP-67](https://github.com/Concord-API/API-5/issues/379) |
| Atualizada em | 04/12/2026 |

## Visão geral

O banco do Ratio é um PostgreSQL 16 com um schema dimensional, o `dw`. Três repositórios mexem nele,
cada um com um papel:

- **API5-Backend:** é a fonte de verdade do schema. As migrations ficam no código da API, e a API
  aplica as que faltam toda vez que sobe.
- **API5-Pipeline:** monta os dados num banco de carga próprio e gera um arquivo de carga que
  substitui todo o conteúdo do `dw` no destino. Ele não muda o schema: usa uma cópia dele, a
  fixture `tests/fixtures/dw_schema.sql`, nos testes.
- **API5-Frontend:** não acessa o banco. Fala só com a API.

O que a frente garante, e onde:

1. **Migrations seguras (DVP-15, DVP-61 e DVP-66):** os testes do `Ratio.Infrastructure.Tests`
   aplicam as migrations num banco vazio e num banco que já tem dados, e travam versão repetida.
   Rodam no job `Database checks`, obrigatório para o merge na `us*`.
2. **Carga que não deixa o banco pela metade (DVP-62):** um teste do Pipeline prova que uma carga
   que falha depois do `TRUNCATE` deixa os dados anteriores intactos.
3. **Fixture alinhada com as migrations (DVP-63 e DVP-67):** o job `Pipeline compatibility` deixa a
   API migrar um banco vazio e compara o schema gerado com a fixture.
4. **Regras para quem muda o banco e para quem opera no cliente:** o processo de mudança, o backup e
   a recuperação, nesta doc.

Com quem a frente conversa:

- **[CI](../ci/README.md) (`victorgsnogueira`):** dona dos workflows. O job `Database checks` foi
  criado por esta frente (DVP-15), e o `Pipeline compatibility` recebeu o check de drift (DVP-63).
  A geração e a publicação da carga são da CI.
- **[Deploy](../deploy/README.md) (`IsaacOliveiraSouza`):** instala a API no servidor do cliente,
  e a API migra o banco ao subir. O preparo do banco e a carga do `dw` estão na doc do Deploy.
- **[Testes](../tests/README.md) (`vp-p`):** os testes da API contra o banco
  (`Ratio.Api.IntegrationTests`) rodam no mesmo job `Database checks`, depois dos desta frente.
- **ETL:** o modelo dimensional, as verificações de integridade da carga e o formato do arquivo de
  carga estão na [documentação do ETL](../../Data/etl-documentation.md).

O que quebra se a frente parar:

- Uma migration que quebra um banco com dados, ou que repete uma versão, deixa de ser pega no PR.
- O Pipeline passa a testar contra uma cópia antiga do schema, e a carga pode falhar só no cliente.
- O cliente fica sem procedimento de backup e de recuperação do banco.

## O que existe

### Banco e schemas

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| PostgreSQL 16 | servidor do banco do cliente; contêiner nos testes e na CI | motor do banco. A API e a busca usam as extensões `unaccent` e `pg_trgm` e a collation ICU `pt-BR` |
| Schema `dw` | banco do cliente e banco de carga do time | modelo dimensional que a API lê e que a carga substitui. Na `main`: 24 tabelas e 11 views materializadas, descritas no [modelo de destino do ETL](../../Data/etl-documentation.md#modelo-de-destino) |
| Schema `migrations`, tabela `schema_versions` | banco do cliente e banco de carga do time | journal do DbUp: um registro por script aplicado. A trava de versão da carga lê daqui |
| Schemas `raw`, `staging` e `etl` | só no banco de carga do time | trabalho do Pipeline. Não vão para o cliente |

### Migrations e testes no Backend

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| Scripts de migration | [`Ratio/Ratio.Infrastructure/Migrations/Scripts/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure/Migrations/Scripts) | um arquivo `VNNN__descricao.sql` por mudança, embutido na DLL da API. Na `main`: de `V001` a `V030`, com dois `V006`, 31 scripts |
| `DatabaseMigrator` | [`Migrations/DatabaseMigrator.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Infrastructure/Migrations/DatabaseMigrator.cs) | aplica os scripts pendentes com o DbUp, um por transação, sob um advisory lock do PostgreSQL. Falha com `A migration <script> falhou.` |
| `DatabaseMigrationService` | [`Ratio.Api/Hosting/DatabaseMigrationService.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Api/Hosting/DatabaseMigrationService.cs) | roda o `DatabaseMigrator` na subida da API. Se falhar, a API não sobe |
| `Ratio.Infrastructure.Tests` | [`Ratio/Ratio.Infrastructure.Tests/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure.Tests) | testes de banco contra um PostgreSQL 16 descartável: migrations, constraints, funções, views e leitores |
| `PostgresFixture` | [`Ratio.Infrastructure.Tests/PostgresFixture.cs`](https://github.com/Concord-API/API5-Backend/blob/main/Ratio/Ratio.Infrastructure.Tests/PostgresFixture.cs) | sobe o contêiner `postgres:16` com ICU `pt-BR`, `unaccent` e `pg_trgm`, e cria um banco novo por teste |
| `DatabaseMigratorTests` | [`Migrations/`](https://github.com/Concord-API/API5-Backend/tree/main/Ratio/Ratio.Infrastructure.Tests/Migrations) | banco vazio, lista exata de scripts, tabelas e views, índice único em toda view materializada, segunda execução sem nada a aplicar, duas instâncias ao mesmo tempo e banco fora do ar |
| `IncrementalUpgradeTests` (DVP-61) | mesma pasta | migra até a `V027`, insere dados, roda o `DatabaseMigrator` e confere que só os scripts pendentes rodaram e que os dados ficaram |
| `MigrationVersionTests` (DVP-66) | mesma pasta | falha se aparecer uma versão repetida além do `V006`, e prova que um banco com só o primeiro `V006` no journal recebe o segundo |
| `DwSchemaConstraintsTests` | mesma pasta | as constraints do `dw` rejeitam o que devem: evento repetido, tema com chave repetida, pesos de força que não somam 1 e outras |
| Job `Database checks` (DVP-15) | [`API5-Backend/.github/workflows/ci.yml`](https://github.com/Concord-API/API5-Backend/blob/main/.github/workflows/ci.yml) | roda o `Ratio.Infrastructure.Tests` e depois o `Ratio.Api.IntegrationTests`. Obrigatório no ruleset da `us*` |
| Artefato `backend-database-test-results-<sha>` | `Backend CI` | `.trx` e cobertura dos dois projetos, guardados por 14 dias |

### Fixture e testes no Pipeline

| Item | Onde fica | Para que serve |
| --- | --- | --- |
| `dw_schema.sql` | [`tests/fixtures/dw_schema.sql`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/fixtures/dw_schema.sql) | cópia do schema `dw` (saída do `pg_dump --schema-only`) que os testes do Pipeline carregam num PostgreSQL descartável |
| `refresh_test_schema.py` | [`scripts/refresh_test_schema.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/scripts/refresh_test_schema.py) | regrava a fixture a partir de um banco migrado pela API |
| `check_schema_drift.py` (DVP-63 e DVP-67) | [`scripts/check_schema_drift.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/scripts/check_schema_drift.py) | compara a fixture com o schema de um banco migrado pela API. Ignora o metadado `pg_attver` (DVP-67) |
| `test_schema_drift.py` | [`tests/test_schema_drift.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/test_schema_drift.py) | testa a comparação: schemas iguais, objeto mudado e `pg_attver` diferente |
| `test_load_failure_rollback.py` (DVP-62) | [`tests/test_load_failure_rollback.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/test_load_failure_rollback.py) | monta uma carga que passa na trava de versão, faz o `TRUNCATE` e falha no insert, e confere que os dados anteriores continuam iguais |
| `test_load_file.py` | [`tests/test_load_file.py`](https://github.com/Concord-API/API5-Pipeline/blob/main/tests/test_load_file.py) | ordem do arquivo de carga, trava de versão e ordem do `REFRESH` das views |
| Passo `Check the pipeline schema fixture` | [`API5-Pipeline/.github/workflows/ci.yml`](https://github.com/Concord-API/API5-Pipeline/blob/main/.github/workflows/ci.yml), job `Pipeline compatibility` | roda o `check_schema_drift.py` contra um banco que a API da mesma branch (ou da `main`) acabou de migrar |

### Secrets e variáveis

- **Secrets:** nenhum de banco na CI. Os bancos da CI são contêineres descartáveis.
- **API:** a connection string `ConnectionStrings:Ratio`. No servidor do cliente, ela fica no
  registro do Windows, gravada pelo instalador (ver [Deploy](../deploy/README.md)).
- **Pipeline:** `DATABASE_URL` (banco de carga do time) e `LOAD_FILE_PATH` (onde gravar o arquivo de
  carga), no `.env` de quem roda.

## Como funciona

### A API migra o banco ao subir

1. O `DatabaseMigrationService` chama o `DatabaseMigrator` antes de a API aceitar requisições.
2. O `DatabaseMigrator` pega o advisory lock do PostgreSQL. Se duas instâncias sobem juntas (os dois
   slots do Deploy, por exemplo), a segunda espera a primeira terminar.
3. Cria o schema `migrations`, se não existe, e o DbUp compara os scripts embutidos na DLL com o
   journal `migrations.schema_versions`.
4. Aplica só os scripts que não estão no journal, em ordem de nome, cada um na sua transação.
5. Se um script falha, a transação dele é desfeita, a API registra `A migration <script> falhou.` e
   não sobe. Os scripts anteriores ficam aplicados.

O DbUp identifica um script pelo **nome completo**, não pelo número. Por isso os dois `V006` convivem
(DVP-66), e por isso renomear um script já aplicado faz o DbUp aplicá-lo de novo.

### A carga entra por cima de um banco com dados

O arquivo de carga do Pipeline é uma transação só: `BEGIN`, trava de versão, `TRUNCATE` de todas as
tabelas do `dw`, dados, `REFRESH` das views e `COMMIT` (detalhes em
[Aplicação de uma carga](../../Data/etl-documentation.md#aplicação-de-uma-carga)).

- **Trava de versão:** compara o maior nome de script do journal com a versão para a qual a carga foi
  gerada. Se o banco nunca foi migrado pela API, ou se a versão é outra, a carga para antes do
  `TRUNCATE`.
- **Falha depois do `TRUNCATE`:** o PostgreSQL desfaz a transação inteira, e o `dw` fica como
  estava. É o que o teste da DVP-62 prova.

### Uma mudança de schema, do PR até o cliente

```mermaid
flowchart TD
    M[migration nova VNNN no Backend] --> T[testes de banco atualizados]
    T --> DC[Database checks no PR para a us*]
    DC --> MG[merge na us* e depois na main]
    MG --> F[Pipeline: fixture regravada<br/>pelo refresh_test_schema.py]
    F --> PC[Pipeline compatibility: drift zerado]
    PC --> L[release da carga na versão nova]
    MG --> R[release da API]
    R --> I[instalação no cliente:<br/>a API sobe e aplica a migration]
    I --> C[carga da mesma versão, com psql]
    L --> C
```

### O que o check de drift compara

O `check_schema_drift.py` não compara o arquivo inteiro. Ele pega só as linhas que começam com
`CREATE`, `ALTER TABLE ONLY` ou `ADD CONSTRAINT`, tira as que têm `pg_attver` e compara as duas
listas ordenadas.

- **Pega:** tabela, view, view materializada, função, índice, sequência ou constraint que entra, sai
  ou muda de nome ou de assinatura.
- **Não pega:** coluna nova, coluna removida ou mudança de tipo ou de `NOT NULL` numa tabela que já
  existe, e mudança no corpo de uma view ou de uma função. No `pg_dump`, essas partes ficam nas
  linhas de baixo do `CREATE`, que o check não lê.

### Quem pode fazer o quê no banco do cliente

| Pode | Não pode, fora de um procedimento combinado com o time |
| --- | --- |
| Consultar os dados pelo Ratio | Dar a outra aplicação a senha do usuário da API ou ligar o frontend direto no banco |
| Aplicar a carga oficial da mesma versão da API, com `psql` | Rodar uma carga de outra versão ou editada à mão |
| Fazer e guardar o backup | Apagar ou editar `migrations.schema_versions` |
| Restaurar um backup, seguindo esta doc | Mudar tabelas, colunas, constraints, views, funções ou índices direto no banco |
| Pedir uma correção ou uma carga nova ao time | Corrigir número ou classificação na mão |

Uma correção urgente direto no banco é exceção: backup antes, script revisado pelo time, registro do
que foi feito e, se mudou estrutura, uma migration depois que reproduza a mudança.

## Decisões

### PostgreSQL 16, com `unaccent`, `pg_trgm` e ICU `pt-BR`

- **Contexto:** a busca de temas é em português, sem acento e com semelhança de texto.
- **Alternativas:** não registradas.
- **Por quê:** as extensões e a collation resolvem a busca dentro do banco, sem serviço de busca à
  parte.
- **Consequências:** o banco do cliente precisa ter essas extensões, e os testes usam o mesmo motor.
  As migrations usam recursos próprios do PostgreSQL (views materializadas, funções em SQL, advisory
  lock), então trocar de banco não é só trocar a connection string.

### DbUp para as migrations, aplicadas pela própria API

- **Contexto:** o banco é do cliente, e a atualização precisa acontecer sem um passo manual de
  schema.
- **Alternativas:** não registradas.
- **Por quê:** os scripts são SQL puro, versionados no Backend e embutidos na DLL. A API aplica o que
  falta ao subir e registra no journal, então instalar a versão nova já atualiza o schema.
- **Consequências:** o usuário da API precisa poder criar objetos no banco (é o dono, na doc do
  Deploy). Não há migration de volta: desfazer é com uma migration nova ou com o backup.

### Testcontainers com PostgreSQL 16 nos testes de banco

- **Contexto:** testar migration, constraint e função exige o mesmo motor do cliente.
- **Alternativas:** banco em memória ou banco compartilhado.
- **Por quê:** um banco em memória não tem as extensões nem a collation, e um compartilhado mistura
  dados entre testes. O contêiner sobe limpo e some no fim.
- **Consequências:** precisa de Docker na máquina e no runner. A imagem é `postgres:16`, sem versão
  menor fixa.

### Um job só para os testes de banco (DVP-15)

- **Contexto:** os testes que precisam de PostgreSQL rodavam no job geral, junto com os demais.
- **Alternativas:** manter tudo no `Backend checks`.
- **Por quê:** separados, os dois jobs rodam em paralelo, e uma falha de banco aparece com nome
  próprio no PR.
- **Consequências:** o `Database checks` é check obrigatório na `us*`, e a cobertura dos dois jobs é
  somada no Sonar.

### O `V006` repetido fica como está (DVP-66)

- **Contexto:** a `main` tem `V006__order_theme_search_by_strength.sql` e `V006__search_synonyms.sql`,
  já aplicados em bancos existentes.
- **Alternativas:** renomear um deles.
- **Por quê:** o DbUp guarda o nome do script no journal. Renomear faria o script rodar de novo num
  banco que já o tem.
- **Consequências:** a regra daqui para a frente é número único. O `MigrationVersionTests` aceita só
  o `V006` repetido e falha com qualquer outro.

### Migrations só acrescentam (expand e contract)

- **Contexto:** no Deploy, a versão anterior da API continua rodando sobre o banco já migrado, na
  troca de slot e depois de um rollback.
- **Alternativas:** não se aplica.
- **Por quê:** se a migration remove ou renomeia algo, a versão anterior quebra.
- **Consequências:** remover ou renomear coluna ou tabela só numa versão seguinte, depois que nenhuma
  versão em uso depende dela.

### O schema vem do Backend, e o Pipeline usa uma cópia testada

- **Contexto:** o Pipeline precisa do schema `dw` nos testes, mas não pode depender do Backend para
  rodar o `pytest`.
- **Alternativas:** o Pipeline criar o próprio schema.
- **Por quê:** uma fonte só para o schema. A fixture é gerada a partir de um banco migrado pela API,
  e o check de drift avisa quando ela fica para trás.
- **Consequências:** toda migration nova pede a fixture regravada no Pipeline. O check só bloqueia o
  merge na `main` do Pipeline: o ruleset da `us*` exige só o `Pipeline checks`.

### A carga substitui o `dw` inteiro, numa transação

- **Contexto:** a carga é o conjunto publicado, não um incremento.
- **Alternativas:** merge linha a linha.
- **Por quê:** o banco fica sempre igual a uma release da carga, e uma falha não deixa meio
  conjunto.
- **Consequências:** a carga apaga o que havia no `dw`. Antes de uma carga, um backup.

### O falso drift do `pg_attver` é ignorado (DVP-67)

- **Contexto:** o dump trazia linhas com `pg_attver`, metadado interno que muda de um banco para
  outro, e o check acusava drift sem mudança real.
- **Alternativas:** nenhuma.
- **Por quê:** é metadado interno, não estrutura.
- **Consequências:** as linhas com `pg_attver` saem da comparação, e um teste garante isso.

## Como fazer

### Criar uma migration nova

**Quando:** qualquer mudança de tabela, coluna, constraint, índice, função ou view do `dw`.

**Antes de começar:** uma task de Backend com a mudança descrita e uma branch de task criada a
partir da `us*`; o SDK .NET do `global.json` e o Docker rodando.

1. Crie o próximo número livre em `Ratio/Ratio.Infrastructure/Migrations/Scripts/`, com três dígitos
   e nome em inglês: `V031__descricao_curta.sql`. Nunca repita um número, nunca edite nem renomeie
   um script que já está na `main`.
2. Siga as regras da mudança:
   - **Coluna nova numa tabela com dados:** sem `NOT NULL` direto. Crie aceitando nulo, preencha e
     só depois ponha o `NOT NULL`, se precisar.
   - **Remover ou renomear:** só numa versão seguinte, depois de nenhum código, view, função ou carga
     usar o objeto (expand e contract).
   - **Mudar tipo:** confira antes os valores que não convertem e decida o que fazer com eles.
   - **Regra de validade:** ponha no banco (`NOT NULL`, `CHECK`, `UNIQUE`, chave estrangeira), não só
     na aplicação.
   - **View materializada nova:** com índice único, porque o `DatabaseMigratorTests` confere isso.
     Se ela depende de outra, o Pipeline já calcula a ordem do `REFRESH`.
3. Atualize os três testes que listam as migrations:
   - `DatabaseMigratorTests`: a lista `Scripts` e, se for o caso, `Tables` ou `MaterializedViews`;
   - `IncrementalUpgradeTests`: a lista dos scripts aplicados depois da `V027`;
   - `MigrationVersionTests`: o total do journal (31 na `main`; some um por script novo).
4. Escreva um teste para a regra nova: o que o banco aceita e o que ele rejeita. Commit `test:`
   vermelho e depois `feat:` com a migration.
5. Rode os testes de banco no próprio computador
   ([Rodar os testes de banco](#rodar-os-testes-de-banco-no-próprio-computador)) e abra o PR para a
   `us*`.
6. Depois do merge, abra a task para regravar a fixture do Pipeline e publicar a carga na versão nova
   (modelo: DVP-86).

**Como conferir:** o check `Database checks` verde no PR.

**Como desfazer:** antes de chegar a algum cliente, `git revert <sha>`. Depois, com uma migration
nova que desfaça a mudança: a que já rodou não pode sair.

### Rodar os testes de banco no próprio computador

**Quando:** antes de abrir um PR que mexe em migration, leitor ou constraint.

**Antes de começar:** o SDK .NET `10.0.401` e o Docker rodando. Na primeira vez, o Testcontainers
baixa a imagem `postgres:16`.

1. Na pasta `Ratio/` do Backend:
   ```
   dotnet test Ratio.Infrastructure.Tests/Ratio.Infrastructure.Tests.csproj -c Release
   ```
   Saída esperada: `Passed! - Failed: 0`, com 287 testes na CI de 03/12/2026.
2. Só os testes de migration:
   ```
   dotnet test Ratio.Infrastructure.Tests/Ratio.Infrastructure.Tests.csproj -c Release --filter "FullyQualifiedName~Ratio.Infrastructure.Tests.Migrations"
   ```

**Como conferir:** código de saída 0.

**Como desfazer:** nada a desfazer: os contêineres são descartados no fim.

### Regravar a fixture do Pipeline depois de uma migration nova

**Quando:** uma migration nova entrou na `main` do Backend, ou o passo `Check the pipeline schema
fixture` falhou.

**Antes de começar:** o Pipeline clonado com o Python 3.12 e o `requirements.txt` instalados; um
PostgreSQL 16 vazio com `unaccent` e `pg_trgm`; e o `pg_dump` 16 no `PATH`.

1. Suba a API da versão nova contra o banco vazio, para ela aplicar as migrations.
2. No Pipeline:
   ```
   python scripts/refresh_test_schema.py <dsn do banco migrado>
   ```
   Saída esperada: `test schema: .../tests/fixtures/dw_schema.sql`.
3. Confira:
   ```
   python -m scripts.check_schema_drift <dsn do banco migrado>
   ```
   Saída esperada: `schema fixture matches the migrated database`.
4. Rode o `pytest` e faça o commit `chore: refresh the dw test schema ...` numa branch de task.

**Como conferir:** o `Pipeline compatibility` verde no PR.

**Como desfazer:** `git revert <sha>`.

### Mudar uma coluna que a carga usa

**Quando:** a mudança atinge uma tabela que o Pipeline preenche.

**Antes de começar:** a migration pronta no Backend ([Criar uma migration nova](#criar-uma-migration-nova)).

1. Na mesma sprint, abra a task do Pipeline para gravar a coluna nova (ou parar de gravar a antiga).
2. Regrave a fixture. Lembre que o check de drift **não acusa** coluna nova ou mudada numa tabela que
   já existe: a fixture tem que ser regravada mesmo com o check verde.
3. Gere a carga a partir do banco de carga migrado pela API nova e publique na versão nova.
4. No cliente, a ordem é: instalar a API nova (que migra) e só depois aplicar a carga da mesma versão.

**Como conferir:** a carga nova entra num banco migrado pela API nova, e o `/health/ready` responde
200.

**Como desfazer:** a carga anterior não entra num banco de versão nova, por causa da trava de versão.
Para voltar, use o backup feito antes da instalação.

### Fazer o backup do banco no servidor do cliente

**Quando:** antes de instalar uma versão nova, antes de cada carga e na rotina que o cliente definir.

**Antes de começar:** o `pg_dump` da mesma versão do PostgreSQL do servidor ou mais nova (no
Windows, em `C:\Program Files\PostgreSQL\16\bin\`); o usuário da API ou outro com leitura em todo o
banco; espaço em disco.

1. Gere o backup no formato do `pg_dump`:
   ```
   pg_dump -h <servidor do banco> -U <usuário da API> -d <banco> -Fc -f ratio-AAAAMMDD.dump
   ```
   A senha é pedida na hora. Sem saída quando dá certo.
2. Confira que o arquivo abre e lista os schemas:
   ```
   pg_restore -l ratio-AAAAMMDD.dump
   ```
   Saída esperada: entre outras, as linhas `SCHEMA - dw` e `SCHEMA - migrations`.
3. Guarde o arquivo num lugar do cliente, com acesso restrito. Ele tem os dados do Ratio: não vai
   para repositório nem para fora do cliente.

**Como conferir:** o passo 2 lista o conteúdo. A prova de verdade é restaurar num banco de teste
(próxima tarefa).

**Como desfazer:** apagar o arquivo.

### Restaurar o banco a partir de um backup

**Quando:** a carga ou a versão nova deixou o banco errado e não dá para corrigir com uma carga ou
uma migration; ou para testar um backup.

**Antes de começar:** o backup; o superusuário do PostgreSQL (o DBA do cliente), porque o backup
recria as extensões; o `pg_restore` da mesma versão do `pg_dump` ou mais nova; e, para restaurar o
banco em uso, os serviços `RatioApi-A` e `RatioApi-B` parados.

1. Para testar o backup, crie um banco novo, com o mesmo dono e a mesma collation do banco do Ratio
   (o comando está em *Preparar o banco num servidor novo*, na doc do [Deploy](../deploy/README.md)),
   sem criar as extensões: o backup cria.
2. Restaure como superusuário:
   ```
   pg_restore -h <servidor do banco> -U <superusuário> -d <banco de destino> --exit-on-error ratio-AAAAMMDD.dump
   ```
   Para restaurar por cima do banco em uso, com os serviços parados, acrescente
   `--clean --if-exists`: ele apaga e recria cada objeto do backup.
3. Confira a versão do schema:
   ```sql
   SELECT max(scriptname) FROM migrations.schema_versions;
   ```
   Saída esperada: o último script da versão da API que vai rodar sobre esse banco.
4. Suba os serviços e confira o `/health/ready`.

**Como conferir:** a versão do passo 3 bate com a da API, o `/health/ready` responde 200 e o Ratio
mostra os temas.

**Como desfazer:** restaurar de novo, a partir do backup anterior.

Este procedimento foi testado em 04/12/2026 num PostgreSQL 16 em contêiner, com o schema `dw` da
fixture e um usuário dono do banco: o backup foi feito com o usuário da API e restaurado com o
superusuário, num banco novo e por cima do existente, com as mesmas tabelas, views, funções, índices,
dados e journal. Restaurar com o usuário da API falha em `must be owner of extension pg_trgm`. Ainda
não foi feito no Windows Server nem na VM de homologação.

### Recuperar de uma carga com problema

**Quando:** a carga falhou ou entrou com dados errados.

1. **A carga falhou** (o `psql` saiu com erro): nada mudou. A transação foi desfeita, inclusive
   depois do `TRUNCATE` (DVP-62). Leia o erro:
   - `O banco não foi migrado pela API`: suba a API contra esse banco antes;
   - `Versão de schema diferente`: baixe a carga da mesma versão da API no ar;
   - qualquer outro: guarde a saída e chame o time. Não rode de novo sem entender.
2. **A carga entrou, mas com dados errados:** aplique a carga anterior, se ela é da mesma versão de
   schema. Se não é, restaure o backup feito antes da carga.

**Como conferir:** `SELECT max(scriptname) FROM migrations.schema_versions;` igual à versão da carga,
e o `/health/ready` com 200.

### Conferir uma mudança de banco antes do merge

**Quando:** na revisão de um PR que mexe no banco.

- A task diz o que muda, por quê e quais objetos são atingidos.
- A migration é nova, com número único, e nenhum script antigo foi editado ou renomeado.
- Regras de validade estão no banco, com um teste que aceita e outro que rejeita.
- Os três testes que listam as migrations foram atualizados.
- Nada foi removido ou renomeado que a versão anterior da API ainda use.
- Se a carga é atingida, a task do Pipeline existe (fixture, carga e publicação).
- O `Database checks` está verde, sem teste desligado.

## Como saber se está funcionando

- **Backend:** o `Database checks` verde nos PRs para a `us*` e na `main`. Na execução da `us0` de
  03/12/2026, o `Ratio.Infrastructure.Tests` passou com 287 testes, em 1 min 18 s.
- **Pipeline:** o `Pipeline checks` e o `Pipeline compatibility` verdes. Na execução da `main` de
  23/11/2026, o `pytest` passou com 524 testes, e o passo de drift imprimiu `schema fixture matches
  the migrated database`.
- **No cliente:**
  - a versão aplicada: `SELECT max(scriptname) FROM migrations.schema_versions;`, igual ao último
    script da API instalada;
  - o `/health/ready` com 200 e `status` "Pronto" depois de uma carga (503 com
    `sem carga publicada` antes);
  - as contagens do `dw` iguais às do `ratio-load.manifest.json` da carga aplicada, por exemplo
    `SELECT count(*) FROM dw.fact_case_event;`;
  - um backup recente que foi restaurado num banco de teste pelo menos uma vez.

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
| --- | --- | --- |
| A API não sobe e o log diz `A migration <script> falhou.` | erro no script ou no banco (permissão, extensão faltando) | ler o erro no log, corrigir com uma migration nova ou acertar o banco. Os scripts anteriores já ficaram aplicados |
| `Database checks` vermelho no `MigrationVersionTests`, `IncrementalUpgradeTests` ou `DatabaseMigratorTests` logo depois de uma migration nova | os três testes listam as migrations e o total do journal | atualizar as listas e o total ([Criar uma migration nova](#criar-uma-migration-nova), passo 3) |
| `Rejects_repeated_migration_versions` falha | número de migration repetido | renomear o script novo (ainda não aplicado em lugar nenhum) para o próximo número livre |
| `Pipeline compatibility` vermelho em `Check the pipeline schema fixture` | a fixture ficou atrás das migrations | [Regravar a fixture do Pipeline](#regravar-a-fixture-do-pipeline-depois-de-uma-migration-nova) |
| Drift acusado sem nenhuma mudança real | metadado `pg_attver` do `pg_dump` | já tratado na DVP-67. Se aparecer outro metadado, ignorá-lo no `schema_signature` com um teste, como na DVP-67 |
| O drift passa, mas os testes do Pipeline quebram ou a carga falha no cliente | coluna mudada numa tabela que já existia: o check não lê as colunas | regravar a fixture sempre que houver migration nova, mesmo com o check verde |
| A carga para com `Versão de schema diferente` | carga e API de versões diferentes | usar a carga da mesma versão da API no ar |
| `pg_restore` falha em `must be owner of extension pg_trgm` | restaurando com o usuário da API | restaurar com o superusuário |

## Para continuar

**Pela metade:**

- **DVP-86 ([#442](https://github.com/Concord-API/API-5/issues/442), `victorgsnogueira`, Todo):**
  regravar a fixture e publicar a carga na versão nova. A branch `us42` do Backend já tem a `V031`, a
  `V032` e a `V033`; a issue cita só a `V031` e a `V032`.
- **Backup no Windows:** o backup e a recuperação desta doc foram testados só em contêiner Linux.
  Falta fazer na VM de homologação, com o PostgreSQL do Windows.
- **DVP-64 ([#375](https://github.com/Concord-API/API-5/issues/375)):** o checklist de implantação,
  backup e recuperação foi cancelado e virou parte desta doc e da doc do Deploy.

**Limitações aceitas:**

- O check de drift não vê colunas nem corpo de view e de função (ver
  [O que o check de drift compara](#o-que-o-check-de-drift-compara)).
- O check de drift só bloqueia o merge na `main` do Pipeline.
- Não existe migration de volta. Desfazer é com migration nova ou com backup.
- A imagem dos testes é `postgres:16`, sem versão menor fixa.
- A trava de versão da carga compara nomes de script em ordem alfabética: funciona enquanto o número
  tiver três dígitos (até a `V999`).

**Melhorias sugeridas:**

- Comparar a fixture inteira no check de drift (todas as linhas, normalizadas), e não só as linhas
  de `CREATE`.
- Exigir o `Pipeline compatibility` também no ruleset da `us*` do Pipeline.
- Fixar a imagem dos testes em `postgres:16.15`, a mesma do `Acceptance`.
- Um script de backup no pacote do Deploy, com a rotina que o cliente definir.
- **Proposta de `JoaoBaranov` para a Sprint 4, que não virou task no board:** inventariar o que é
  próprio do PostgreSQL no Backend e no Pipeline (extensões, funções, views materializadas, `COPY`,
  `TRUNCATE`, `pg_dump`, Npgsql, DbUp), barrar na CI dependência nova sem registro e fazer uma prova
  do fluxo principal no SQL Server, caso o cliente exija esse banco.

**Acessos para quem assumir:**

- Escrita no `API5-Backend` e no `API5-Pipeline` (PRs para a `us*`).
- Membro do time `code-reviewers`, para aprovar PRs para a `main`.
- Docker na máquina, para os testes de banco.
- No cliente: o contato do DBA, que tem o superusuário do PostgreSQL.

## Referências

**Tasks e PRs:**

| Task | PRs |
| --- | --- |
| [DVP-15](https://github.com/Concord-API/API-5/issues/258) Run the database checks in their own CI job | [Backend #83](https://github.com/Concord-API/API5-Backend/pull/83) |
| [DVP-16](https://github.com/Concord-API/API-5/issues/259) Document PostgreSQL 16, Testcontainers and DbUp in the database tests | sem PR; o conteúdo está em [Decisões](#decisões) |
| [DVP-61](https://github.com/Concord-API/API-5/issues/372) Test an incremental upgrade of a database that already has data | [Backend #166](https://github.com/Concord-API/API5-Backend/pull/166) |
| [DVP-62](https://github.com/Concord-API/API-5/issues/373) Test that a load failing after the truncate leaves the previous data intact | [Pipeline #60](https://github.com/Concord-API/API5-Pipeline/pull/60) |
| [DVP-63](https://github.com/Concord-API/API-5/issues/374) Detect drift between the pipeline schema fixture and the backend migrations | [Pipeline #61](https://github.com/Concord-API/API5-Pipeline/pull/61) |
| [DVP-66](https://github.com/Concord-API/API-5/issues/377) Validate the migration tool against repeated versions | [Backend #167](https://github.com/Concord-API/API5-Backend/pull/167) |
| [DVP-67](https://github.com/Concord-API/API-5/issues/379) Fix false schema drift detection for PostgreSQL metadata | [Pipeline #64](https://github.com/Concord-API/API5-Pipeline/pull/64) |
| [DVP-64](https://github.com/Concord-API/API-5/issues/375) Write the database deployment, backup and recovery checklist for the client server | cancelada; o conteúdo está nesta doc |

**Docs das outras frentes:** [CI](../ci/README.md), [Deploy](../deploy/README.md),
[Testes](../tests/README.md) e a [documentação do ETL](../../Data/etl-documentation.md).

**Documentação oficial:**

- [PostgreSQL 16](https://www.postgresql.org/docs/16/): [`pg_dump`](https://www.postgresql.org/docs/16/app-pgdump.html),
  [`pg_restore`](https://www.postgresql.org/docs/16/app-pgrestore.html),
  [`unaccent`](https://www.postgresql.org/docs/16/unaccent.html),
  [`pg_trgm`](https://www.postgresql.org/docs/16/pgtrgm.html) e
  [advisory locks](https://www.postgresql.org/docs/16/explicit-locking.html#ADVISORY-LOCKS).
- [DbUp](https://dbup.readthedocs.io/) 6.1.2 (`dbup-postgresql`).
- [Npgsql](https://www.npgsql.org/doc/) 9.0.3 e [Dapper](https://github.com/DapperLib/Dapper) 2.1.35.
- [Testcontainers for .NET](https://dotnet.testcontainers.org/modules/postgres/) 4.7.0 e
  [Testcontainers for Python](https://testcontainers-python.readthedocs.io/).
- Python 3.12, [psycopg2](https://www.psycopg.org/docs/) e [pytest](https://docs.pytest.org/).
