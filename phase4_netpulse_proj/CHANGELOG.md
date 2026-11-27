# Changelog

Notable project changes are recorded here.

## 2026-11-27

### Added

- Built the modular NetPulse FastAPI application with validated Pydantic
  schemas, device routes, service rules, and an in-memory repository.
- Added health, device registration/listing/retrieval, status update, and alert
  endpoints, plus Swagger examples and documented error responses.
- Added UTC alert recording for online-to-offline transitions. Initial offline
  registration and repeated offline updates do not create extra alerts.
- Added automated API, service, repository, ORM, and migration tests.
- Added SQLAlchemy ORM models for devices and alerts, MySQL connection
  configuration, and a session dependency.
- Added a MySQL repository with transaction rollback and duplicate-key error
  translation. Repository selection is configurable with
  `DEVICE_REPOSITORY`; the in-memory backend remains the default.
- Initialized Alembic and added migrations to create the device and alert
  tables, then add an optional `devices.location` column. The second migration
  supports downgrade and re-upgrade.
- Added documentation for local setup, API usage, database configuration, and
  migration commands.

### Verification

- The project test suite passed: 33 tests.
- Migration upgrade/downgrade/re-upgrade behavior was tested using an isolated
  SQLite database, and Alembic emitted MySQL DDL for both migrations.
- Applying migrations to a live MySQL server still requires valid database
  credentials and a reachable configured database.
