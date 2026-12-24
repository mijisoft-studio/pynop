# PyNop 0.3.0rc1 verification

## Scope

The CLI and experimental SQL Server APIs target nopCommerce 4.20, 4.30, 4.40,
4.50, 4.60, 4.70, 4.80 and 4.90. The full check examines 32 table names.
Three tables were introduced after 4.30. A release match means that the expected
column names were found. It does not prove the installed patch level, type
compatibility, or correct storefront behavior.

| Check | Coverage | Review build |
| --- | --- | --- |
| Source models | Eight tagged releases and SQL name mappings | Compared |
| Python suite | Driver doubles, model snapshots, read-only CLI, field validation | Run locally |
| Database round trips | In-memory SQLite with SQL translation for eight synthetic schemas | Run locally |
| Native T-SQL | Disposable SQL Server LocalDB databases with synthetic tables | CI job included, pending execution |
| Actual nopCommerce stores | Clean installations and customized staging copies | Pending |
| Public distribution | Python build, Twine, trusted publishing | Check the corresponding GitHub Actions run and PyPI release history |

## Reproduce

From the unpacked source distribution, run the following in a clean environment.

```console
python -m pip install ".[dev]"
python -m unittest discover -s tests -v
python -m build
python -m twine check --strict dist/*
```

The database tests exercise catalog inserts, updates, binary round trips,
customer and order projections, private annotations, reservation conflicts,
stale updates and forced history failures. SQLite substitutes metadata queries,
UTC timestamps and RETURNING for SQL Server OUTPUT. Synthetic columns are
simplified. This cannot test pyodbc parameter binding or the actual schema.

On Windows with SQL Server LocalDB and Microsoft ODBC Driver 17 or 18, use
PowerShell for the native test. It only targets the local MSSQLLocalDB instance,
creates databases with random names and removes those databases after testing.
It does not consume NOP_DB_DSN.

```powershell
SqlLocalDB start MSSQLLocalDB
$env:PYNOP_TEST_LOCALDB = "1"
try { python -m unittest discover -s tests -p test_store.py -v }
finally { Remove-Item Env:PYNOP_TEST_LOCALDB }
```

## Staging acceptance

Use a read-only SQL account with metadata access for each store. For a single
profile use the following command with its expected series.

```console
nopcommerce schema --all --expect 4.80 --json
```

For all eight stores, set the read-only DSN variables PYNOP_STAGE_420 through
PYNOP_STAGE_490 in increments of 10. Run the bundled verification script from
the source root. It reports all missing or mismatched stores and exits nonzero
unless all eight pass. It never prints connection details or customer rows.

```console
python tests/verify_staging.py
```

For write acceptance, restore a disposable copy for each release and perform the
[Product](product-compatibility.md) and [catalog](catalog-compatibility.md) checks.
Confirm that a private note stays private and verify a stock adjustment and its
history through nopCommerce. Check storefront caches, plugin tables, permissions
and triggers. Restore the clean copies afterward. Do not publish a production
compatibility claim before recording these results.
