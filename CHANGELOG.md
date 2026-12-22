# Changelog

## 0.2.0

- Removed connection-string printing and implicit server, database and administrator defaults. Supply explicit settings before upgrading scheduled jobs.
- Added named DSN support, configurable drivers, ODBC value escaping and context managers for DB and AutoDao.
- Added JSON product output, version reporting and the python module entry point. Removed debug output.
- Product lists default to 50 rows. Pass `--limit 0` to retrieve all rows. Invalid arguments exit with status 2.
- Exposed the documented `NopTool.set_dao` hook.
- This version follows the standalone main branch. Check downstream imports of `pynop.core` before upgrading. Those modules are outside this distribution.
