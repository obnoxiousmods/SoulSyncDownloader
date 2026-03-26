import logging
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from app.services import download_tracker
from app.services import slskd as slskd_module

logger = logging.getLogger(__name__)


async def list_downloads(request: Request):
    params = dict(request.query_params)
    filters = {}
    if params.get("status"):
        filters["status"] = params["status"]
    if params.get("search"):
        filters["search"] = params["search"]
    page = int(params.get("page", 1))
    limit = int(params.get("limit", 25))
    result = await download_tracker.get_downloads(filters, page, limit)
    return JSONResponse(result)


async def get_download(request: Request):
    doc_key = request.path_params["id"]
    from app.database import get_database
    db = await get_database()
    if db is None:
        return JSONResponse({"error": "Database not available"}, status_code=503)
    try:
        doc = await db.collection("downloads").get(doc_key)
        if not doc:
            return JSONResponse({"error": "Not found"}, status_code=404)
        return JSONResponse(doc)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


async def cancel_download(request: Request):
    doc_key = request.path_params["id"]
    from app.database import get_database
    db = await get_database()
    if db is None:
        return JSONResponse({"error": "Database not available"}, status_code=503)
    try:
        doc = await db.collection("downloads").get(doc_key)
        if not doc:
            return JSONResponse({"error": "Not found"}, status_code=404)
        client = slskd_module.get_client()
        if client and doc.get("slskd_id") and doc.get("username"):
            await client.delete_download(doc["username"], doc["slskd_id"])
        await download_tracker.update_download_status(doc_key, "cancelled")
        return JSONResponse({"success": True})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


async def sync_downloads(request: Request):
    client = slskd_module.get_client()
    if client is None:
        return JSONResponse({"error": "slskd client not configured"}, status_code=503)
    synced = await download_tracker.sync_with_slskd(client)
    return JSONResponse({"success": True, "synced": synced})


async def get_stats(request: Request):
    stats = await download_tracker.get_stats()
    return JSONResponse(stats)


routes = [
    Route("/api/downloads", list_downloads, methods=["GET"]),
    Route("/api/downloads/stats", get_stats, methods=["GET"]),
    Route("/api/downloads/sync", sync_downloads, methods=["POST"]),
    Route("/api/downloads/{id}", get_download, methods=["GET"]),
    Route("/api/downloads/{id}", cancel_download, methods=["DELETE"]),
]
