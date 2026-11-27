# NetPulse

A small FastAPI architecture exercise for registering routers, switches, and
servers and tracking their status. It does not probe devices or provide
production monitoring.

## Run

With Python 3.10 or later:

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Interactive API documentation is available at http://127.0.0.1:8000/docs.
Opening http://127.0.0.1:8000 redirects to the interactive documentation.
Swagger UI assets are served locally from the installed `swagger-ui-py`
package, so the docs do not require a CDN connection.
FastAPI generates `/openapi.json` from the registered routes, their response
codes, and Pydantic request and response models. Swagger UI reads that schema
to display the API and its examples.

## Database configuration

Copy `.env.example` to `.env` and set the MySQL connection values for your
environment. `DATABASE_URL`, when provided, takes precedence over the
individual connection settings and must use the `mysql+pymysql://` driver URL.
If it is omitted or empty, the URL is assembled from `MYSQL_HOST`,
`MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, and `MYSQL_PASSWORD`.
The SQLAlchemy engine and session dependency are available in
`app/db/session.py`. SQLAlchemy ORM models for devices and alerts are defined
separately from the Pydantic API schemas in `app/db/models.py`. The API
uses the in-memory repository by default. Set `DEVICE_REPOSITORY=mysql` in
`.env` to use the MySQL repository; requests then use a SQLAlchemy session
dependency. The in-memory backend remains available for isolated tests and
local development. Set `DEVICE_REPOSITORY=mongo` to use the MongoDB repository.

### MongoDB

The MongoDB backend uses synchronous PyMongo. Set `MONGODB_URI`,
`MONGODB_DB_NAME`, `DEVICES_COLLECTION`, and `ALERTS_COLLECTION` in `.env`;
the defaults are shown in `.env.example`. The application creates a MongoDB
client during startup, ensures the collection indexes before serving requests,
and closes the client during shutdown. MongoDB connectivity is required only
when this backend is selected.

The `devices.device_id` index is unique. The alerts collection has indexes on
`device_id` and `timestamp`. To initialize/verify them outside application
startup and inspect the collections and unique index, run from the project
root:

```sh
.venv/bin/python -c 'from app.db.collections import ensure_indexes; from app.db.mongo import create_mongo_client, get_db; client = create_mongo_client(); db = get_db(client); ensure_indexes(db); print(db.list_collection_names(), db.devices.index_information()); client.close()'
```

Documents store UUIDs, IPv4 addresses, and enum values in JSON-compatible
forms; MongoDB's internal `_id` is removed when converting documents back to
API models. The optional `location` field defaults to `None` when reading
older device documents that do not contain it.

## Database migrations

After copying `.env.example` to `.env`, creating the MySQL database, and
setting its connection values, run these commands from the project root to
apply the initial migration and inspect the applied version and migration
history:

```sh
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic history
```

`current` prints the revision applied to the configured database;
`history` lists available revisions. To generate a migration after changing
the ORM models, use:

```sh
.venv/bin/alembic revision --autogenerate -m "describe schema change"
```

Review generated migrations before applying them. Alembic uses
`DATABASE_URL` from `app/config.py`, so it supports either the direct URL or
the individual MySQL environment settings.

### Example: add optional device location

The second revision adds nullable `devices.location` for schema evolution.
To reproduce the workflow on a database already at the first revision, first
update the model, then generate and review the migration:

```sh
# app/db/models.py now includes nullable Device.location
.venv/bin/alembic revision --autogenerate -m "add optional device location"
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/alembic downgrade -1
.venv/bin/alembic upgrade head
```

The generated revision is committed in `alembic/versions`; do not generate it
again when using this checkout. `downgrade -1` removes the column and moves
back to the initial revision; `upgrade head` reapplies it.

## API

- `POST /devices` registers a device, for example
  `{"name": "core-router", "device_type": "router", "ip_address": "192.0.2.1"}`.
  Device types are `router`, `switch`, and `server`; `ip_address` must be IPv4.
  `location` is optional. Status is `online` or `offline` and defaults to
  `online`. Returns all device fields, including `device_id`. A UUID may be
  supplied as `device_id`; otherwise one is generated. A duplicate ID returns
  409.
- `GET /devices` lists devices; `GET /devices/{device_id}` retrieves one.
- `PATCH /devices/{device_id}/status` changes status, for example
  `{"status": "offline"}`.
- `GET /alerts` lists alerts with `device_id`, `message`, and UTC `timestamp`.
- `GET /health` returns `{"status": "ok"}`.

An alert is recorded only for an **online-to-offline transition**. Repeated
offline updates and initial offline registration do not create an alert.
Unknown device IDs return 404, and invalid input returns 422.

All data is stored in memory in a single application process and is lost on
restart. Multiple workers have independent stores; this is not a shared or
persistent database.

Routes delegate to a device service, which coordinates the selected repository
and alert events. The in-memory, MySQL, and MongoDB repositories implement the
same device and alert operations through a shared protocol. The service
serializes operations within one process; this lock does not provide
cross-process transaction guarantees for database-backed deployments.

## Test alerts in Swagger

1. Open http://127.0.0.1:8000/docs and expand `POST /devices`. Select **Try it
   out**, enter `{"name":"router-1","device_type":"router","ip_address":"192.0.2.1"}`
   and select **Execute**. Copy `device_id` from the 201 response.
2. Expand `PATCH /devices/{device_id}/status`, select **Try it out**, enter the
   copied ID and `{"status":"offline"}`, then select **Execute** twice.
3. Expand `GET /alerts`, select **Try it out** and **Execute**. The response
   contains one new alert for that device, with a UTC timestamp. Existing alerts
   from earlier tests may also appear.

## Tests

```sh
pip install -r requirements-dev.txt
python -m pytest -q
```
