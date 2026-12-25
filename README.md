# PyNop · pynop-cli

Install the `pynop-cli` distribution and run `pynop`. The `nopcommerce` alias still works. Reinstall after updating this checkout to create the new command. Older wheels may only provide `nopcommerce`.

Inspect a nopCommerce catalog from a terminal or query its SQL Server database from Python. Look up a SKU, export product summaries as JSON, or check connectivity before an ETL job starts.

[PyPI](https://pypi.org/project/pynop-cli/) · [Source](https://github.com/mijisoft-studio/pynop) · [Release notes](https://github.com/mijisoft-studio/pynop/blob/release/0.3.0rc1/CHANGELOG.md)

## Prerelease 0.3.0rc1

For prerelease testing, use the exact version below once available on PyPI, or install the corresponding wheel locally. See the [user guide](docs/user-guide.md).

```console
python -m pip install "pynop-cli==0.3.0rc1"
pynop --version
pynop schema --all --expect 4.80 --json
```

Use the expected series of your staging database. The full check reads metadata
for 32 possible table names. A match does not validate field types, constraints,
application behavior or a specific patch. See [verification](docs/verification.md).

## Install

Use Python 3.9+ in a dedicated virtual environment. Install the Microsoft ODBC Driver for SQL Server on the machine running the commands. Linux also needs a driver manager such as unixODBC.

```console
python -m pip install .
pynop --version
```

Run these commands from the repository root. An unpinned PyPI install may select an older stable version.

**Upgrading from 0.1.x** — Check imports before upgrading. This package exposes `pynop` and its standalone modules. Applications importing `pynop.core` should keep their existing environment until migrated. The separate PyPI distribution `pynop` shares this import name. Install the two distributions in separate environments.

## Connect

Use a read-only account for the CLI. Configure one of these options in the process environment.

| Setting | Purpose |
| --- | --- |
| `NOP_DB_DSN` | An existing DSN name or complete trusted ODBC connection string. Takes precedence over individual fields. |
| `NOP_DB_SERVER`, `NOP_DB_NAME` | Server and database for SQL authentication |
| `NOP_DB_USERNAME`, `NOP_DB_PASSWORD` | SQL credentials supplied by your secret manager or execution environment |
| `NOP_DB_DRIVER` | Optional driver name for SQL authentication. Defaults to ODBC Driver 17 for SQL Server. |

For example, with a configured DSN in PowerShell, run the following commands.

```powershell
$env:NOP_DB_DSN = "CatalogReader"
pynop ping
pynop product list --limit 10
pynop product get-by-sku ABC123 --json
```

On Linux or macOS, set `export NOP_DB_DSN=CatalogReader` first. Use `python -m pynop` in place of `pynop` if your scripts directory is outside PATH.

## Command reference

| Command | Result |
| --- | --- |
| `schema --all [--expect SERIES] [--json]` | Check catalog, customer, order, shipment and inventory tables. Exit 1 on mismatch. |
| `schema --details [--json]` | Include pictures, attributes, combinations and specifications in the catalog check. |
| `schema --catalog [--json]` | Compare all seven catalog tables. Returns 1 if they have no common release. |
| `schema [--json]` | Check Product column names against 4.20–4.90. Returns 1 on no match. |
| `ping` | Prints OK when SQL Server returns 1 |
| `product list [--limit N] [--json]` | ID, SKU and name in ID order. Defaults to 50 rows. Zero loads the full catalog into memory. |
| `product get-by-sku SKU [--json]` | All product columns for the lowest matching ID, including unpublished or deleted items |

JSON output contains an array for lists and one object for a SKU. Decimal and date values are strings. Text listings shorten names to 50 characters. A successful command exits with 0. Database failures, missing settings and missing products return 1. Invalid arguments return 2. Diagnostics go to stderr.

## Python API

```python
from pynop import AutoDao
from pynop.config import get_connection_dict_from_env

with AutoDao(get_connection_dict_from_env()) as dao:
    product = dao.get_one_row_dict(
        "SELECT Id, Name FROM Product WHERE Sku = ?", ["ABC123"]
    )
    if product is not None:
        print(product["Name"])
```

The CLI only runs reads. Python update methods commit individually. Closing a context releases the connection and does not group writes into a transaction. Validate writes against a staging copy of your schema first.

For legacy integrations, `NopTool.set_dao(dao)` loads shared catalog caches. Keep the DAO open while using the helpers and use one store per process. Product insert and update templates require `DB_VERSION=4_4` or `4_8` for the corresponding schema.

## Experimental Product compatibility

Run `pynop schema --json` with a read-only account on SQL Server 2016+.
Only metadata is read. The [release comparison](docs/product-compatibility.md)
explains why several series can match. A match checks names only. Test using a
disposable staging database before enabling writes. Live SQL Server integration
has not been verified across these releases.

```python
from pynop.product_schema import ProductWriter, inspect_product

# Using an open AutoDao
report = inspect_product(dao)
print(report["candidates"])
writer = ProductWriter(dao, version="4.80")  # or "auto" for a matching column set
# On staging with write permissions, each operation commits immediately.
# updated = writer.update(123, {"Name": "Example"})
```

The opt-in writer rechecks metadata per call. Use `insert(values)` with all
required fields and store-specific settings, or `update(id, changes)` with
only the fields to change. Both return the affected row, or None if no row
matched. Id and timestamps are managed automatically. Supply both age fields
explicitly on 4.90 inserts. CartPrice is accepted only when present. Other
extra columns block writes. Do not pass a legacy NopData template unchanged.
This path bypasses nopCommerce events and caches, including NopTool caches.

## Categories, manufacturers, stores and mappings

Use `pynop schema --catalog` to check which releases match all seven tables.
The [catalog guide](docs/catalog-compatibility.md) lists version differences,
mapping names and examples of opt-in writes. The same staging precautions apply.

## Pictures, attributes and specifications

Run `pynop schema --details --json` or `inspect_catalog(dao, details=True)`
for the extended check. CatalogWriter supports direct inserts and partial updates
on these tables. For 4.70+ use separate picture links for attribute values and
combinations. See the [table list and examples](docs/catalog-compatibility.md#pictures-attributes-and-specifications).

## Customers, orders and stock

```python
from pynop.commerce import Commerce
from pynop.catalog_schema import inspect_store

# Use a dedicated open AutoDao.
if "4.80" not in inspect_store(dao)["candidates"]:
    raise RuntimeError("Unexpected staging schema")
store = Commerce(dao, version="4.80")
summary = store.order(1001)
lines = store.items(1001)
stock = store.inventory(91)  # product ID
```

See the [commerce guide](docs/commerce.md) for projections, private annotations,
stock conflicts, and transaction boundaries.

## Development

```console
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python -m build
python -m twine check --strict dist/*
```

Default tests use simulated ODBC and in-memory SQLite. Windows CI adds SQL Server LocalDB. See the [release guide](https://github.com/mijisoft-studio/pynop/blob/main/RELEASING.md) for publishing.

## License

MIT
