"""Read-only catalog commands for nopCommerce."""
import argparse
import json
import sys

from pynop import AutoDao, __version__
from pynop.config import ConfigurationError, get_connection_dict_from_env


def _limit(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("limit must be zero or greater")
    return number


def _parser():
    parser = argparse.ArgumentParser(prog="nopcommerce", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("ping", help="Check SQL Server connectivity")
    product = commands.add_parser("product", help="Inspect catalog products")
    actions = product.add_subparsers(dest="action", required=True)
    get = actions.add_parser("get-by-sku", help="Find one product by SKU")
    get.add_argument("sku")
    listing = actions.add_parser("list", help="List products in ID order")
    listing.add_argument("--limit", type=_limit, default=50, help="Max rows (50 by default, 0 for all)")
    for action in (get, listing):
        action.add_argument("--json", action="store_true", help="Emit JSON for automation")
    return parser


def _run(args, dao):
    if args.command == "ping":
        if dao.get_one_value("SELECT 1") != 1:
            print("Unexpected result", file=sys.stderr)
            return 1
        print("OK")
    elif args.action == "get-by-sku":
        row = dao.get_one_row_dict("SELECT TOP (1) * FROM Product WHERE Sku = ? ORDER BY Id", [args.sku])
        if row is None:
            print("Not found", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(row, default=str))
        else:
            for key, value in sorted(row.items()):
                print(f"  {key}: {value}")
    else:
        top = "TOP (?) " if args.limit else ""
        rows = dao.get_list(f"SELECT {top}Id, Sku, Name FROM Product ORDER BY Id",
                            [args.limit] if args.limit else [])
        if args.json:
            print(json.dumps(rows, default=str))
        else:
            for row in rows:
                print(row["Id"], row["Sku"], (row["Name"] or "")[:50])
    return 0


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        config = get_connection_dict_from_env()
        with AutoDao(config) as dao:
            return _run(args, dao)
    except ConfigurationError as error:
        print(error, file=sys.stderr)
    except ImportError:
        print("Install pyodbc and the system ODBC driver manager.", file=sys.stderr)
    except Exception as error:
        # Driver messages can contain credentials or connection strings.
        import pyodbc

        if not isinstance(error, pyodbc.Error):
            raise
        print("Database operation failed. Check driver, connection and permissions.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
