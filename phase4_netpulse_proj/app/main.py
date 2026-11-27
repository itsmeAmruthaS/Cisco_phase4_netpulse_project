from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from swagger_ui.utils import SWAGGER_UI_PY_ROOT

from app.config import DEVICE_REPOSITORY
from app.db.collections import ensure_indexes
from app.db.mongo import create_mongo_client, get_db
from app.repositories.device_repository import InMemoryDeviceRepository
from app.repositories.mongo_device_repository import MongoDeviceRepository
from app.routes.devices import router
from app.services.device_service import DeviceService


def create_app(repository_backend: str | None = None) -> FastAPI:
    backend = (repository_backend or DEVICE_REPOSITORY).lower()
    if backend not in {"memory", "mysql", "mongo"}:
        raise ValueError(
            "repository_backend must be 'memory', 'mysql', or 'mongo'"
        )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if backend != "mongo":
            yield
            return

        client = create_mongo_client()
        try:
            db = get_db(client)
            ensure_indexes(db)
            application.state.device_service = DeviceService(
                MongoDeviceRepository(db),
                lock=application.state.device_service_lock,
            )
            application.state.mongo_client = client
            yield
        finally:
            application.state.mongo_client = None
            client.close()

    application = FastAPI(
        title="NetPulse", version="1.0.0", docs_url=None, lifespan=lifespan
    )
    application.state.repository_backend = backend
    application.state.device_service = DeviceService(InMemoryDeviceRepository())
    application.state.device_service_lock = Lock()
    application.state.mongo_client = None
    application.include_router(router)
    application.mount(
        "/swagger-assets",
        StaticFiles(directory=SWAGGER_UI_PY_ROOT / "static"),
        name="swagger-assets",
    )

    @application.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    @application.get("/docs", include_in_schema=False)
    def swagger_ui(request: Request) -> HTMLResponse:
        root_path = request.scope.get("root_path", "").rstrip("/")
        return get_swagger_ui_html(
            openapi_url=root_path + "/openapi.json",
            title=f"{application.title} - Swagger UI",
            swagger_js_url=root_path + "/swagger-assets/swagger-ui-bundle.js",
            swagger_css_url=root_path + "/swagger-assets/swagger-ui.css",
            swagger_favicon_url=root_path + "/swagger-assets/favicon-32x32.png",
        )

    return application


app = create_app()
