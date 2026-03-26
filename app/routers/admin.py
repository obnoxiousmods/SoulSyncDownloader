import logging
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from app.config import get_config, update_config
from app.database import test_connection as test_db_connection
from app.services import slskd as slskd_module

logger = logging.getLogger(__name__)


async def get_admin_config(request: Request):
    config = get_config()
    safe = {
        "app": {k: v for k, v in config["app"].items() if k != "secret_key"},
        "slskd": {**config["slskd"], "api_key": "***" if config["slskd"]["api_key"] else ""},
        "database": {**config["database"], "password": "***" if config["database"]["password"] else ""},
        "search": config["search"],
        "ui": config["ui"],
    }
    return JSONResponse(safe)


async def update_admin_config(request: Request):
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    if data.get("slskd", {}).get("api_key") == "***":
        data["slskd"].pop("api_key", None)
    if data.get("database", {}).get("password") == "***":
        data["database"].pop("password", None)
    updated = update_config(data)
    slskd_module.reinit_client(updated)
    return JSONResponse({"success": True})


async def test_slskd(request: Request):
    config = get_config()
    client = slskd_module.get_client()
    if client is None:
        client = slskd_module.SlskdClient(
            config["slskd"]["base_url"],
            config["slskd"]["api_key"],
            config["slskd"]["timeout"],
        )
    result = await client.test_connection()
    return JSONResponse(result)


async def test_database(request: Request):
    config = get_config()
    success = await test_db_connection(config)
    return JSONResponse({"success": success})


async def get_logs(request: Request):
    return JSONResponse({"logs": []})


routes = [
    Route("/api/admin/config", get_admin_config, methods=["GET"]),
    Route("/api/admin/config", update_admin_config, methods=["PUT"]),
    Route("/api/admin/test-slskd", test_slskd, methods=["POST"]),
    Route("/api/admin/test-db", test_database, methods=["POST"]),
    Route("/api/admin/logs", get_logs, methods=["GET"]),
]
