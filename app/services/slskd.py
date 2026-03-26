import asyncio
import logging
from typing import Optional
import httpx

logger = logging.getLogger(__name__)


class SlskdClient:
    def __init__(self, base_url: str, api_key: str, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers={"X-API-Key": self.api_key},
                timeout=self.timeout,
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def test_connection(self) -> dict:
        try:
            client = self._get_client()
            resp = await client.get("/api/v0/application")
            resp.raise_for_status()
            return {"success": True, "data": resp.json()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def search(self, query: str, filters: dict = None) -> dict:
        """Start a search and poll for results."""
        POLL_INTERVAL_SECONDS = 0.5
        client = self._get_client()
        payload = {
            "searchText": query,
            "fileLimit": filters.get("results_limit", 50) if filters else 50,
        }
        resp = await client.post("/api/v0/searches", json=payload)
        resp.raise_for_status()
        search_data = resp.json()
        search_id = search_data.get("id")
        timeout = filters.get("search_timeout", 10) if filters else 10
        poll_iterations = int(timeout / POLL_INTERVAL_SECONDS)
        data = search_data
        for _ in range(poll_iterations):
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
            result_resp = await client.get(
                f"/api/v0/searches/{search_id}", params={"includeResponses": True}
            )
            result_resp.raise_for_status()
            data = result_resp.json()
            state = data.get("state", "")
            if state in ("Completed", "TimedOut", "Cancelled"):
                break
        responses = data.get("responses", [])
        results = []
        for response in responses:
            username = response.get("username", "")
            upload_speed = response.get("uploadSpeed", 0)
            for file_info in response.get("files", []):
                attrs = {a["attribute"]: a["value"] for a in file_info.get("attributes", [])}
                bitrate = attrs.get(1, attrs.get(0, 0))
                if filters:
                    min_bitrate = filters.get("min_bitrate")
                    max_size = filters.get("max_size")
                    min_speed = filters.get("min_speed")
                    file_type = filters.get("file_type", "any")
                    if file_type == "audio":
                        filename = file_info.get("filename", "").lower()
                        audio_exts = (".mp3", ".flac", ".aac", ".ogg", ".wav", ".m4a", ".wma", ".opus")
                        if not any(filename.endswith(ext) for ext in audio_exts):
                            continue
                    if min_bitrate and bitrate and bitrate < int(min_bitrate):
                        continue
                    size = file_info.get("size", 0)
                    if max_size and size > int(max_size) * 1024 * 1024:
                        continue
                    if min_speed and upload_speed and upload_speed < int(min_speed) * 1024:
                        continue
                results.append({
                    "username": username,
                    "filename": file_info.get("filename", ""),
                    "size": file_info.get("size", 0),
                    "bitrate": bitrate,
                    "speed": response.get("uploadSpeed", 0),
                    "search_id": search_id,
                })
        return {"search_id": search_id, "results": results, "total": len(results)}

    async def download(self, username: str, filename: str, size: int) -> dict:
        client = self._get_client()
        payload = [{"filename": filename, "size": size}]
        resp = await client.post(f"/api/v0/transfers/downloads/{username}", json=payload)
        resp.raise_for_status()
        return resp.json()

    async def get_downloads(self) -> list:
        client = self._get_client()
        resp = await client.get("/api/v0/transfers/downloads")
        resp.raise_for_status()
        return resp.json()

    async def get_download_status(self, username: str, file_id: str) -> dict:
        client = self._get_client()
        resp = await client.get(f"/api/v0/transfers/downloads/{username}/{file_id}")
        resp.raise_for_status()
        return resp.json()

    async def delete_download(self, username: str, file_id: str) -> bool:
        client = self._get_client()
        resp = await client.delete(f"/api/v0/transfers/downloads/{username}/{file_id}")
        return resp.status_code in (200, 204)


_client_instance = None


def get_client():
    return _client_instance


def reinit_client(config: dict):
    global _client_instance
    slskd_config = config.get("slskd", {})
    if slskd_config.get("base_url") and slskd_config.get("api_key"):
        _client_instance = SlskdClient(
            slskd_config["base_url"],
            slskd_config["api_key"],
            slskd_config.get("timeout", 30),
        )
    else:
        _client_instance = SlskdClient(
            slskd_config.get("base_url", "http://localhost:5030"),
            slskd_config.get("api_key", ""),
            slskd_config.get("timeout", 30),
        )
