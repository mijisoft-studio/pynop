# PyNop

Install the `pynop-cli` distribution and run `pynop`. The `nopcommerce` alias still works. Reinstall after updating this checkout to create the new command. Older wheels may only provide `nopcommerce`.

**Python tools for nopCommerce on Microsoft SQL Server**

Check connectivity before an ETL run, look up a product by SKU, or query catalog data from a Python script. PyNop connects directly to SQL Server through `pyodbc`.

[User guide](docs/user-guide.md) · [Python example](#query-a-product-from-python) · [Compatibility](#compatibility) · [Report an issue](https://github.com/mijisoft-studio/pynop/issues)

| Use | Name |
| --- | --- |
| Python distribution | `pynop-cli` |
| Python import | `pynop` |
| Terminal command | `pynop` |

## Quick start on Windows

Install Python 3.9 or later and a Microsoft ODBC driver for SQL Server. Run these commands in PowerShell from the repository root. The virtual environment keeps this checkout separate from other packages that use the same Python import name.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\pynop.exe --help
```

> [!WARNING]
> Version 0.1.0 prints the ODBC connection string. Use a password-free connection with a read-only staging account. Keep terminal output private and exclude it from shared logs. Set the connection explicitly before running any database command.

Replace `CatalogReader` with a SQL Server DSN configured for Windows authentication. The `DSN=` prefix is required in this example.

```powershell
$env:NOP_DB_DSN = "DSN=CatalogReader;Trusted_Connection=yes;"
$nop = ".\.venv\Scripts\pynop.exe"
& $nop ping
& $nop product list --limit 10
& $nop product get-by-sku "MY-SKU"
```

A successful ping prints `OK`. The list command returns product IDs, SKUs and names. Replace `MY-SKU` with a SKU from that list to inspect its product row.

## Query a product from Python

Save this as `lookup.py` and run it in the same PowerShell session with `.\.venv\Scripts\python.exe lookup.py`. Replace the example SKU first.

```python
import os

from pynop import AutoDao
from pynop.config import get_connection_dict_from_env

if not os.environ.get("NOP_DB_DSN", "").strip():
    raise SystemExit("Set NOP_DB_DSN before connecting.")

dao = AutoDao(get_connection_dict_from_env())
try:
    row = dao.get_one_row_dict(
        "SELECT TOP (1) Id, Sku, Name, Price FROM Product WHERE Sku = ? ORDER BY Id",
        ["MY-SKU"],
    )
    print(row if row is not None else "SKU not found")
finally:
    dao.db.close()
```

## Compatibility

| Capability | Repository version 0.1.0 | Review build 0.3.0rc1 |
| --- | --- | --- |
| Ping, product list and SKU lookup | Available | Available |
| Default product list size | All rows | 50 rows |
| JSON output and schema checks | Unavailable | Available |
| Version-aware catalog writes | Legacy SQL templates only | Experimental |
| Customer, order and warehouse API | Unavailable | Selected operations |

The separate review build compares column names across nopCommerce 4.20–4.90. Live SQL Server validation is pending. Installing this checkout does not install the review build.

For automation, duplicate SKUs, Linux setup and release-specific examples, see the [full user guide](docs/user-guide.md).

## License

MIT
