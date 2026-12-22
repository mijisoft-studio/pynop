"""SQL Server connection settings. Never log the returned string."""
import os
from typing import Any

PYODBC_MSSQL_DRIVER = "ODBC Driver 17 for SQL Server"


class ConfigurationError(ValueError):
    """A missing or unsupported database setting."""


def get_connection_dict_from_env(prefix: str = "NOP_DB") -> dict[str, Any]:
    """A named DSN or full ODBC string takes precedence over SQL auth."""
    def setting(key, default=""):
        return os.getenv(f"{prefix}_{key}", default).strip()

    dsn = setting("DSN")
    return {
        "db_engine": "DSN" if dsn else setting("ENGINE", "MSSQL"),
        "db_server": dsn or setting("SERVER"),
        "db_name": "" if dsn else setting("NAME"),
        "db_username": "" if dsn else setting("USERNAME"),
        "db_password": "" if dsn else os.getenv(f"{prefix}_PASSWORD", ""),
        "db_driver": setting("DRIVER", PYODBC_MSSQL_DRIVER),
    }


def _quote(value: str) -> str:
    if "\x00" in value:
        raise ConfigurationError("ODBC settings cannot contain null characters.")
    return "{" + value.replace("}", "}}") + "}"


def get_connection_string(conn: dict[str, Any], driver: str = PYODBC_MSSQL_DRIVER) -> str:
    """Validate settings and escape individual ODBC values."""
    engine = (conn.get("db_engine") or "MSSQL").strip().upper()
    if engine == "DSN":
        dsn = (conn.get("db_server") or "").strip()
        if not dsn or "\x00" in dsn:
            raise ConfigurationError("Set NOP_DB_DSN to a DSN name or ODBC string.")
        return dsn if "=" in dsn else "DSN=" + _quote(dsn)
    if engine != "MSSQL":
        raise ConfigurationError("Use MSSQL or DSN for db_engine.")
    fields = {
        "DRIVER": conn.get("db_driver") or driver,
        "SERVER": conn.get("db_server"),
        "DATABASE": conn.get("db_name"),
        "UID": conn.get("db_username"),
        "PWD": conn.get("db_password"),
    }
    if not all(fields.values()):
        raise ConfigurationError(
            "Set NOP_DB_SERVER, NOP_DB_NAME, NOP_DB_USERNAME and NOP_DB_PASSWORD "
            "or supply NOP_DB_DSN."
        )
    return ";".join(f"{key}={_quote(value)}" for key, value in fields.items())
