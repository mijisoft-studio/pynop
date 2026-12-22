# pynop-cli

Inspect a nopCommerce catalog from a terminal or query its SQL Server database from Python. Look up a SKU, export product summaries as JSON, or check connectivity before an ETL job starts.

[PyPI](https://pypi.org/project/pynop-cli/) · [Source](https://github.com/mijisoft-studio/pynop) · [Release notes](https://github.com/mijisoft-studio/pynop/blob/main/CHANGELOG.md)

## Install

Use Python 3.9+ in a dedicated virtual environment. Install the Microsoft ODBC Driver for SQL Server on the machine running the commands. Linux also needs a driver manager such as unixODBC.

```console
python -m pip install pynop-cli
nopcommerce --version
```

For an unreleased checkout, run `python -m pip install .` from the repository root instead.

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
nopcommerce ping
nopcommerce product list --limit 10
nopcommerce product get-by-sku ABC123 --json
```

On Linux or macOS, set `export NOP_DB_DSN=CatalogReader` first. Use `python -m pynop` in place of `nopcommerce` if your scripts directory is outside PATH.

## Command reference

| Command | Result |
| --- | --- |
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

## Development

```console
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python -m build
python -m twine check --strict dist/*
```

Tests use a simulated ODBC driver. See the [release guide](https://github.com/mijisoft-studio/pynop/blob/main/RELEASING.md) for publishing.

## License

MIT
