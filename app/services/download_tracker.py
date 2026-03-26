import logging
from datetime import datetime, timezone
from typing import Optional
from app.database import get_database

logger = logging.getLogger(__name__)


def _utcnow():
    return datetime.now(timezone.utc).isoformat()


async def add_download(download_data: dict) -> dict:
    db = await get_database()
    if db is None:
        return {}
    collection = db.collection("downloads")
    doc = {
        "filename": download_data.get("filename", ""),
        "username": download_data.get("username", ""),
        "size": download_data.get("size", 0),
        "status": "queued",
        "progress": 0,
        "slskd_id": download_data.get("slskd_id", ""),
        "search_id": download_data.get("search_id", ""),
        "started_at": _utcnow(),
        "updated_at": _utcnow(),
        "completed_at": None,
    }
    result = await collection.insert(doc, return_new=True)
    return result.get("new", doc)


async def update_download_status(doc_key: str, status: str, progress: float = None, slskd_id: str = None) -> dict:
    db = await get_database()
    if db is None:
        return {}
    collection = db.collection("downloads")
    updates = {"status": status, "updated_at": _utcnow()}
    if progress is not None:
        updates["progress"] = progress
    if slskd_id:
        updates["slskd_id"] = slskd_id
    if status in ("completed", "failed", "cancelled"):
        updates["completed_at"] = _utcnow()
    result = await collection.update({"_key": doc_key, **updates}, return_new=True)
    return result.get("new", {})


async def get_downloads(filters: dict = None, page: int = 1, limit: int = 25) -> dict:
    db = await get_database()
    if db is None:
        return {"items": [], "total": 0, "page": page, "limit": limit}
    offset = (page - 1) * limit
    filter_parts = []
    bind_vars = {"offset": offset, "limit": limit}
    if filters:
        if filters.get("status"):
            filter_parts.append("doc.status == @status")
            bind_vars["status"] = filters["status"]
        if filters.get("search"):
            filter_parts.append("CONTAINS(LOWER(doc.filename), LOWER(@search))")
            bind_vars["search"] = filters["search"]
    filter_clause = "FILTER " + " AND ".join(filter_parts) if filter_parts else ""
    query = f"""
        FOR doc IN downloads
        {filter_clause}
        SORT doc.started_at DESC
        LIMIT @offset, @limit
        RETURN doc
    """
    count_query = f"FOR doc IN downloads {filter_clause} COLLECT WITH COUNT INTO length RETURN length"
    cursor = await db.aql.execute(query, bind_vars=bind_vars)
    items = [doc async for doc in cursor]
    count_cursor = await db.aql.execute(
        count_query,
        bind_vars={k: v for k, v in bind_vars.items() if k not in ("offset", "limit")},
    )
    total = 0
    async for row in count_cursor:
        total = row
    return {"items": items, "total": total, "page": page, "limit": limit}


async def get_stats() -> dict:
    db = await get_database()
    if db is None:
        return {"total": 0, "queued": 0, "in_progress": 0, "completed": 0, "failed": 0}
    query = """
        FOR doc IN downloads
        COLLECT status = doc.status WITH COUNT INTO count
        RETURN {status: status, count: count}
    """
    cursor = await db.aql.execute(query)
    stats = {"total": 0, "queued": 0, "in_progress": 0, "completed": 0, "failed": 0}
    async for row in cursor:
        s = row["status"]
        count = row["count"]
        stats["total"] += count
        if s in stats:
            stats[s] = count
    return stats


async def sync_with_slskd(slskd_client) -> int:
    db = await get_database()
    if db is None:
        return 0
    try:
        slskd_downloads = await slskd_client.get_downloads()
    except Exception as e:
        logger.error(f"Failed to fetch slskd downloads: {e}")
        return 0
    synced = 0
    for user_downloads in slskd_downloads:
        username = user_downloads.get("username", "")
        for dl in user_downloads.get("directories", []):
            for file in dl.get("files", []):
                file_id = file.get("id", "")
                state = file.get("state", "").lower()
                status_map = {
                    "completed": "completed",
                    "succeeded": "completed",
                    "inprogress": "in_progress",
                    "requested": "queued",
                    "queued": "queued",
                    "failed": "failed",
                    "cancelled": "cancelled",
                }
                status = status_map.get(state, "unknown")
                bytes_transferred = file.get("bytesTransferred", 0)
                size = file.get("size") or 0
                if size <= 0:
                    logger.warning(
                        "File size missing or zero for slskd file_id=%s; progress will be 0", file_id
                    )
                    progress = 0.0
                else:
                    progress = round((bytes_transferred / size) * 100, 1)
                query = "FOR doc IN downloads FILTER doc.slskd_id == @id RETURN doc._key"
                cursor = await db.aql.execute(query, bind_vars={"id": file_id})
                keys = [k async for k in cursor]
                if keys:
                    await update_download_status(keys[0], status, progress)
                    synced += 1
    return synced
