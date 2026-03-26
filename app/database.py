import logging
from typing import Optional
from app.services.arango_client import AsyncArangoClient

logger = logging.getLogger(__name__)

_client: Optional[AsyncArangoClient] = None
_db = None

COLLECTIONS = ["downloads", "searches", "settings"]


async def init_database(config: dict):
    global _client, _db
    db_config = config["database"]
    _client = AsyncArangoClient(
        hosts=f"http://{db_config['host']}:{db_config['port']}",
        username=db_config["username"],
        password=db_config["password"],
    )
    sys_db = await _client.db("_system", username=db_config["username"], password=db_config["password"])
    db_name = db_config["database"]
    if not await sys_db.has_database(db_name):
        await sys_db.create_database(db_name)
    _db = await _client.db(db_name, username=db_config["username"], password=db_config["password"])
    for collection_name in COLLECTIONS:
        if not await _db.has_collection(collection_name):
            await _db.create_collection(collection_name)
    logger.info("Database initialized successfully")
    return _db


async def get_database():
    return _db


async def close_database():
    global _client
    if _client:
        await _client.close()
        _client = None


async def test_connection(config: dict) -> bool:
    try:
        db_config = config["database"]
        client = AsyncArangoClient(
            hosts=f"http://{db_config['host']}:{db_config['port']}",
            username=db_config["username"],
            password=db_config["password"],
        )
        sys_db = await client.db("_system", username=db_config["username"], password=db_config["password"])
        await sys_db.version()
        await client.close()
        return True
    except Exception as e:
        logger.error(f"Database connection test failed: {e}")
        return False
