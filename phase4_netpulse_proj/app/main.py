from threading import Lock

from fastapi import FastAPI, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from swagger_ui.utils import SWAGGER_UI_PY_ROOT

from app.config import DEVICE_REPOSITORY
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import router
from app.services.device_service import DeviceService


def create_app(repository_backend: str | None = None) -> FastAPI:
    application = FastAPI(title="NetPulse", version="1.0.0", docs_url=None)
    backend = (repository_backend or DEVICE_REPOSITORY).lower()
    if backend not in {"memory", "mysql"}:
        raise ValueError("repository_backend must be either 'memory' or 'mysql'")
    application.state.repository_backend = backend
    application.state.device_service = DeviceService(InMemoryDeviceRepository())
    application.state.device_service_lock = Lock()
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
