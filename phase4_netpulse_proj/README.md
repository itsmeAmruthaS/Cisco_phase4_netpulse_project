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
Swagger UI assets are served locally from the installed `swagger-ui-py`
package, so the docs do not require a CDN connection.
FastAPI generates `/openapi.json` from the registered routes, their response
codes, and Pydantic request and response models. Swagger UI reads that schema
to display the API and its examples.

## API

- `POST /devices` registers a device, for example
  `{"name": "core-router", "device_type": "router", "ip_address": "192.0.2.1"}`.
  Device types are `router`, `switch`, and `server`; `ip_address` must be IPv4.
  Status is `online` or `offline` and defaults to `online`. Returns all device
  fields, including `device_id`. A UUID may be supplied as `device_id`;
  otherwise one is generated. A duplicate ID returns 409.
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

Routes delegate to a device service, which coordinates the in-memory repository
and alert events. The repository owns both device and alert storage. The service
serializes access to keep status transitions and alerts consistent within the
process.

A future database repository can implement the same device and alert operations
and be injected into `DeviceService` in `app/main.py`. The current service and
event annotations name the in-memory class; a shared repository protocol would
allow a different implementation to satisfy the same typed interface. The
database implementation would also need transactional concurrency guarantees
for duplicate registration and status transitions; a process-local lock alone
would not protect multiple workers. The service's business rules can remain the
same, although transaction boundaries may need to be added.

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
