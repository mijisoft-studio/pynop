"""Read-only metadata verification for eight independently configured staging DSNs."""
import json
import os

from pynop import AutoDao
from pynop.catalog_schema import inspect_store
from pynop.product_schema import PROFILES


def verify():
    results = {}
    for version in PROFILES:
        name = "PYNOP_STAGE_" + version.replace(".", "")
        dsn = os.getenv(name, "").strip()
        if not dsn:
            results[version] = {"status": "unconfigured"}
            continue
        try:
            with AutoDao(db_engine="DSN", db_server=dsn) as dao:
                report = inspect_store(dao)
            matches = report["candidates"]
            results[version] = {
                "status": "matched" if version in matches else "mismatch",
                "candidates": matches,
                "check_tables": [table for table, info in report["tables"].items()
                                 if version not in info["candidates"] + info.get("absent_in", [])],
            }
        except Exception as error:
            results[version] = {"status": "failed", "error_type": type(error).__name__}
    print(json.dumps(results, indent=2))
    return int(any(r["status"] != "matched" for r in results.values()))


if __name__ == "__main__":
    raise SystemExit(verify())
