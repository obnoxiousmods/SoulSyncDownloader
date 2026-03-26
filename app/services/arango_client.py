"""
Minimal async ArangoDB client built on httpx.
Covers the subset of the REST API used by SoulSync.
"""
import logging
from typing import Any, AsyncIterator, Optional
import httpx

logger = logging.getLogger(__name__)


class ArangoError(Exception):
    pass


class ArangoCursor:
    """Async-iterable over AQL query results."""

    def __init__(self, items: list):
        self._items = items
        self._index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._index >= len(self._items):
            raise StopAsyncIteration
        item = self._items[self._index]
        self._index += 1
        return item


class ArangoCollection:
    def __init__(self, db: "ArangoDatabase", name: str):
        self._db = db
        self._name = name

    async def insert(self, doc: dict, return_new: bool = False) -> dict:
        params = {}
        if return_new:
            params["returnNew"] = "true"
        resp = await self._db._post(
            f"/_api/document/{self._name}",
            json=doc,
            params=params,
        )
        return resp

    async def get(self, key: str) -> Optional[dict]:
        try:
            return await self._db._get(f"/_api/document/{self._name}/{key}")
        except ArangoError:
            return None

    async def update(self, doc: dict, return_new: bool = False) -> dict:
        key = doc.get("_key")
        if not key:
            raise ArangoError("Document must have _key to update")
        params = {}
        if return_new:
            params["returnNew"] = "true"
        return await self._db._patch(
            f"/_api/document/{self._name}/{key}",
            json=doc,
            params=params,
        )

    async def delete(self, key: str) -> dict:
        return await self._db._delete(f"/_api/document/{self._name}/{key}")


class AQL:
    def __init__(self, db: "ArangoDatabase"):
        self._db = db

    async def execute(self, query: str, bind_vars: dict = None) -> ArangoCursor:
        payload: dict[str, Any] = {"query": query}
        if bind_vars:
            payload["bindVars"] = bind_vars
        resp = await self._db._post("/_api/cursor", json=payload)
        items = resp.get("result", [])
        # Follow hasMore cursors
        cursor_id = resp.get("id")
        has_more = resp.get("hasMore", False)
        while has_more and cursor_id:
            next_resp = await self._db._put(f"/_api/cursor/{cursor_id}")
            items.extend(next_resp.get("result", []))
            has_more = next_resp.get("hasMore", False)
            cursor_id = next_resp.get("id", cursor_id)
        return ArangoCursor(items)


class ArangoDatabase:
    def __init__(self, client: httpx.AsyncClient, db_name: str):
        self._client = client
        self._db_name = db_name
        self.aql = AQL(self)

    def _db_prefix(self):
        return f"/_db/{self._db_name}"

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        url = self._db_prefix() + path
        resp = await self._client.request(method, url, **kwargs)
        if resp.status_code == 404:
            raise ArangoError(f"Not found: {url}")
        if resp.status_code >= 400:
            try:
                err = resp.json()
                raise ArangoError(err.get("errorMessage", f"HTTP {resp.status_code}"))
            except Exception as e:
                if isinstance(e, ArangoError):
                    raise
                raise ArangoError(f"HTTP {resp.status_code}")
        return resp.json()

    async def _get(self, path: str, **kwargs) -> dict:
        return await self._request("GET", path, **kwargs)

    async def _post(self, path: str, **kwargs) -> dict:
        return await self._request("POST", path, **kwargs)

    async def _patch(self, path: str, **kwargs) -> dict:
        return await self._request("PATCH", path, **kwargs)

    async def _put(self, path: str, **kwargs) -> dict:
        return await self._request("PUT", path, **kwargs)

    async def _delete(self, path: str, **kwargs) -> dict:
        return await self._request("DELETE", path, **kwargs)

    async def has_collection(self, name: str) -> bool:
        try:
            await self._get(f"/_api/collection/{name}")
            return True
        except ArangoError:
            return False

    async def create_collection(self, name: str) -> dict:
        return await self._post("/_api/collection", json={"name": name})

    def collection(self, name: str) -> ArangoCollection:
        return ArangoCollection(self, name)


class ArangoSystemDatabase:
    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        resp = await self._client.request(method, path, **kwargs)
        if resp.status_code >= 400:
            try:
                err = resp.json()
                raise ArangoError(err.get("errorMessage", f"HTTP {resp.status_code}"))
            except Exception as e:
                if isinstance(e, ArangoError):
                    raise
                raise ArangoError(f"HTTP {resp.status_code}")
        return resp.json()

    async def version(self) -> dict:
        return await self._request("GET", "/_api/version")

    async def has_database(self, name: str) -> bool:
        resp = await self._request("GET", "/_api/database")
        return name in resp.get("result", [])

    async def create_database(self, name: str) -> dict:
        return await self._request("POST", "/_api/database", json={"name": name})


class AsyncArangoClient:
    """
    Async ArangoDB client using httpx.
    Replaces aioarango with no external dependency issues.
    """

    def __init__(self, hosts: str, username: str = "root", password: str = ""):
        self._base_url = hosts.rstrip("/")
        self._username = username
        self._password = password
        self._http: Optional[httpx.AsyncClient] = None

    def _get_http(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                base_url=self._base_url,
                auth=(self._username, self._password),
                timeout=10,
            )
        return self._http

    async def db(
        self,
        db_name: str,
        username: str = None,
        password: str = None,
    ):
        user = username or self._username
        pwd = password if password is not None else self._password
        if db_name == "_system":
            client = httpx.AsyncClient(
                base_url=self._base_url,
                auth=(user, pwd),
                timeout=10,
            )
            return ArangoSystemDatabase(client)
        client = httpx.AsyncClient(
            base_url=self._base_url,
            auth=(user, pwd),
            timeout=30,
        )
        return ArangoDatabase(client, db_name)

    async def close(self):
        if self._http and not self._http.is_closed:
            await self._http.aclose()
