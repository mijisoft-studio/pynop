# PyNop user guide

Install the `pynop-cli` distribution and run `pynop`. The `nopcommerce` alias still works. Reinstall after updating this checkout to create the new command. Older wheels may only provide `nopcommerce`.

[README](../README.md) · [Connection setup](#connection-setup) · [Product inspection](#product-inspection) · [Python and ETL](#python-and-etl) · [Review build](#review-build-030rc1) · [Troubleshooting](#troubleshooting)

## Choose your installation

Use a dedicated virtual environment. Both the standalone `pynop-cli` distribution and a separate distribution called `pynop` use the import name `pynop`. Keep them in separate environments.

For this prerelease, start with the [installation instructions](../README.md#install). The commands below also cover older 0.1.0 checkouts. On Linux use this example from the repository root. Linux requires an ODBC driver manager such as unixODBC and a SQL Server ODBC driver.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
pynop --help
```

Check the installed distribution from the environment's Python interpreter.

```console
python -m pip show pynop-cli
```

The commands below assume an activated environment. In PowerShell, you can use `.\.venv\Scripts\pynop.exe` in place of `pynop`.

## Connection setup

> [!WARNING]
> The 0.1.0 database layer prints the complete connection string, including any password it contains. Use a read-only identity and password-free integrated authentication. Do not put passwords in this version's connection settings. Do not share raw logs.

Configure a staging SQL Server DSN with the same architecture as the Python interpreter. Explicitly select the intended database in that DSN. For Windows integrated authentication, use the following PowerShell setting.

```powershell
$env:NOP_DB_DSN = "DSN=CatalogReader;Trusted_Connection=yes;"
```

On Linux, if the DSN already has password-free authentication configured, use the following shell setting.

```bash
export NOP_DB_DSN='DSN=CatalogReader;'
```

The setting applies to the current shell and child processes. A scheduled task needs its own configuration and access to the DSN under its run account. In 0.1.0, the value is passed directly to ODBC. A bare DSN name is insufficient. The DSN overrides individual server, database and credential settings. Avoid relying on built-in connection defaults.

## Product inspection

| Command | Result |
| --- | --- |
| `pynop ping` | Executes `SELECT 1`. Look for `OK`. |
| `pynop product list --limit 10` | Prints ten rows at most, ordered by product ID. Names are shortened to 50 characters. |
| `pynop product get-by-sku "ABC123"` | Prints all columns of one matching product. Missing SKUs produce `Not found` and exit code 1. |
| `pynop product --help` | Lists product subcommands. |

Use a positive limit. Version 0.1.0 loads all products when the limit is omitted or zero. A successful ping confirms connectivity only. The product list also checks that the account can read the Product table.

The SKU lookup can include unpublished and deleted rows. Version 0.1.0 does not specify which row to return for duplicate SKUs. For a deterministic export, select the fields and filters explicitly.

## Python and ETL

This example selects all active matches for one SKU. Pass values through parameter markers. Keep SQL identifiers fixed in the application.

```python
import os

from pynop import AutoDao
from pynop.config import get_connection_dict_from_env

def active_matches(sku):
    if not os.environ.get("NOP_DB_DSN", "").strip():
        raise RuntimeError("A staging DSN is required")
    dao = AutoDao(get_connection_dict_from_env())
    try:
        return dao.get_list(
            "SELECT Id, Sku, Name, Price FROM Product "
            "WHERE Sku = ? AND Published = 1 AND Deleted = 0 ORDER BY Id",
            [sku],
        )
    finally:
        dao.db.close()

for product in active_matches("ABC123"):
    print(product["Id"], product["Name"])
```

| Python helper | Use |
| --- | --- |
| `AutoDao.get_one_value` | Read a scalar such as a count. |
| `AutoDao.get_one_row_dict` | Read one row or receive `None`. |
| `AutoDao.get_list` | Retrieve rows as a list of dictionaries. |
| `pynop.nop_tools.set_dao` | Initialize shared catalog caches for an existing integration. Keep the connection open and use one store per process. |
| `NopData` and `NopQuery` | Access legacy product defaults, caches and SQL templates. |

For an existing sync project, pass its selected database configuration to `AutoDao` through the application's adapter. Avoid using legacy writes on an unverified store. The `4_4` and `4_8` product templates reference a custom `CartPrice` column. Direct database changes bypass application events and cache invalidation.

## Review build 0.3.0rc1

This section covers 0.3.0rc1. Use a fresh environment in the directory containing the extracted wheel. The first command creates that environment on Windows.

```powershell
py -m venv .review
.\.review\Scripts\python.exe -m pip install .\pynop_cli-0.3.0rc1-py3-none-any.whl
$rc = ".\.review\Scripts\pynop.exe"
if (-not (Test-Path $rc)) { $rc = ".\.review\Scripts\nopcommerce.exe" }
& $rc --version
$env:NOP_DB_DSN = "DSN=CatalogReader;Trusted_Connection=yes;"
& $rc ping
& $rc schema --all --expect 4.80 --json
if ($LASTEXITCODE -ne 0) { throw "Check schema and connection before continuing" }
```

Replace `4.80` with the expected series. The checker targets SQL Server 2016+ and compares names against eight release profiles from 4.20 through 4.90.

| Command | Scope |
| --- | --- |
| `schema` | Product columns and optional CartPrice |
| `schema --catalog` | Seven catalog tables |
| `schema --details` | Catalog plus pictures, attributes, combinations and specifications |
| `schema --all` | Up to 32 table names, including customers, orders, shipments and warehouses |
| `product list --limit 20 --json` | Product summaries as a JSON array |
| `product get-by-sku ABC123 --json` | The lowest-ID matching product as a JSON object |

The `candidates` array lists compatible series. Multiple candidates mean that the inspected columns cannot distinguish those releases. An empty array can indicate custom columns, an incomplete upgrade or restricted metadata access. Check each table's missing and extra columns. A match does not verify data types, constraints, plugins or storefront behavior.

### Read orders and warehouse stock

Run this example using the review interpreter. Replace the IDs with staging IDs. The example checks metadata before reading business data.

```python
from pynop import AutoDao
from pynop.catalog_schema import inspect_store
from pynop.commerce import Commerce
from pynop.config import get_connection_dict_from_env

with AutoDao(get_connection_dict_from_env()) as dao:
    if "4.80" not in inspect_store(dao)["candidates"]:
        raise RuntimeError("Unexpected staging schema")
    store = Commerce(dao, version="4.80")
    order = store.order(1001)
    items = store.items(1001)
    stock = store.inventory(91)
    print(len(items), len(stock))
```

### Write operations

Use disposable staging copies with backups. The CLI is read-only. Python writes commit immediately, and separate calls do not form a single transaction.

| API | Behavior |
| --- | --- |
| `ProductWriter.update` | Changes specified product fields and the update timestamp. |
| `CatalogWriter.insert` and `update` | Validate target columns and write catalog records or mapping rows. Check for duplicate links before inserting. |
| `Commerce.set_customer_comment` | Replaces an internal customer comment. |
| `Commerce.add_order_note` | Appends a private order note. |
| `Commerce.set_stock` | Requires an inventory row ID and expected count. Checks reservations and records history in the same transaction. |

For example, the following calls are commented out to prevent accidental changes. Use them inside an open staging connection after verifying the profile.

```python
from pynop.product_schema import ProductWriter
from pynop.catalog_schema import CatalogWriter

# ProductWriter(dao, "4.80").update(91, {"Name": "Demo product"})
# CatalogWriter(dao, "4.80").update("Category", 12, {"DisplayOrder": 3})
# store.set_stock(17, expected=12, quantity=10, reason="Cycle count")
```

Use `inventory(product_id)` to find the inventory row ID. If a stock change returns `None`, check the current stock, reservations and row ID before retrying. For attribute pictures in 4.70 and later, use the dedicated link tables. Binary updates require the PictureBinary row ID and do not regenerate thumbnails.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Command missing | Run the executable inside the virtual environment. |
| Unrecognized `schema` or `--json` | Check the installed distribution version and wheel. These options require the review build described above. |
| ODBC cannot find the DSN | Verify the DSN spelling, driver, Python architecture and account running the command. |
| Ping succeeds but products fail | Check the selected database and SELECT permission on Product. |
| No matching release | Review missing columns, custom fields and SQL Server metadata permissions. |
| Missing required field | Check non-nullable columns and database defaults on the staging copy. |

When reporting a problem, include the package version, Python version, target nopCommerce series and a sanitized error summary. Remove connection strings, hostnames and store data.
