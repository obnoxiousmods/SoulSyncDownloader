import logging
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from app.services import slskd as slskd_module
from app.services import download_tracker
from app.config import get_config

logger = logging.getLogger(__name__)


async def search(request: Request):
    params = dict(request.query_params)
    query = params.get("q", "").strip()
    if not query:
        return JSONResponse({"error": "Query parameter 'q' is required"}, status_code=400)
    config = get_config()
    filters = {
        "file_type": params.get("file_type", "audio"),
        "min_bitrate": params.get("min_bitrate"),
        "max_size": params.get("max_size"),
        "min_speed": params.get("min_speed"),
        "results_limit": int(params.get("results_limit", config["search"]["default_results_limit"])),
        "search_timeout": config["search"]["search_timeout"],
    }
    client = slskd_module.get_client()
    if client is None:
        return JSONResponse({"error": "slskd client not configured"}, status_code=503)
    try:
        results = await client.search(query, filters)
        return JSONResponse(results)
    except Exception as e:
        logger.error(f"Search error: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)


async def queue_download(request: Request):
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)
    username = data.get("username")
    filename = data.get("filename")
    size = data.get("size", 0)
    search_id = data.get("search_id", "")
    if not username or not filename:
        return JSONResponse({"error": "username and filename are required"}, status_code=400)
    client = slskd_module.get_client()
    if client is None:
        return JSONResponse({"error": "slskd client not configured"}, status_code=503)
    try:
        result = await client.download(username, filename, size)
        files = result if isinstance(result, list) else [result]
        slskd_id = files[0].get("id", "") if files else ""
        db_entry = await download_tracker.add_download({
            "filename": filename,
            "username": username,
            "size": size,
            "search_id": search_id,
            "slskd_id": slskd_id,
        })
        return JSONResponse({"success": True, "download": db_entry})
    except Exception as e:
        logger.error(f"Download error: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)


routes = [
    Route("/api/search", search, methods=["GET"]),
    Route("/api/download", queue_download, methods=["POST"]),
]
