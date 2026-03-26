from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from app.config import update_config, get_config
from app.database import init_database, test_connection as test_db_connection
from app.services import slskd as slskd_module


async def complete_setup(request: Request):
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    updates = {}
    if "slskd" in data:
        updates["slskd"] = data["slskd"]
    if "database" in data:
        updates["database"] = data["database"]
    updates["app"] = {"setup_complete": True}
    config = update_config(updates)
    slskd_module.reinit_client(config)
    try:
        await init_database(config)
    except Exception as e:
        return JSONResponse({"error": f"Database init failed: {e}"}, status_code=500)
    return JSONResponse({"success": True})


async def test_slskd_setup(request: Request):
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    from app.services.slskd import SlskdClient
    client = SlskdClient(
        data.get("base_url", "http://localhost:5030"),
        data.get("api_key", ""),
        30,
    )
    result = await client.test_connection()
    await client.close()
    return JSONResponse(result)


async def test_db_setup(request: Request):
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    config = {"database": data}
    success = await test_db_connection(config)
    return JSONResponse({"success": success})


routes = [
    Route("/api/setup/complete", complete_setup, methods=["POST"]),
    Route("/api/setup/test-slskd", test_slskd_setup, methods=["POST"]),
    Route("/api/setup/test-db", test_db_setup, methods=["POST"]),
]
