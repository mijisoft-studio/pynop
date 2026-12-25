# Changelog

## 0.3.0rc1

- Use `pynop` for CLI commands. The `nopcommerce` alias remains available for existing scripts.

- Added commerce reads, internal annotations and guarded stock updates with history.
- Added schema --all and --expect, eight synthetic database profiles and a LocalDB CI job.
- Capture SQL output before committing single-row writes and roll back failures.
- Added schema --details and experimental writes for 14 picture, attribute and specification tables, including the 4.70 picture link changes.
- Added read-only SQL Server column checks for Product and six related tables across 4.20–4.90.
- Added experimental ProductWriter and CatalogWriter for explicit inserts and partial updates.

## 0.2.0

- Removed connection-string printing and implicit server, database and administrator defaults. Supply explicit settings before upgrading scheduled jobs.
- Added named DSN support, configurable drivers, ODBC value escaping and context managers for DB and AutoDao.
- Added JSON product output, version reporting and the python module entry point. Removed debug output.
- Product lists default to 50 rows. Pass `--limit 0` to retrieve all rows. Invalid arguments exit with status 2.
- Exposed the documented `NopTool.set_dao` hook.
- This version follows the standalone main branch. Check downstream imports of `pynop.core` before upgrading. Those modules are outside this distribution.
