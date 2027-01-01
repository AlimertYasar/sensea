"""Object storage for pictures (Discover, outfits, wardrobe): a private Cloudflare R2 bucket, or a local folder in development.

R2 speaks the S3 API, so requests are signed with AWS Signature V4 here (a few lines, no SDK). The bucket stays private:
the app gets links signed for a short time. Links are signed at the start of the UTC day, so the same picture keeps the
same address all day and phones can cache it.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import quote

import httpx

log = logging.getLogger("sensea")

FREE_BYTES = 10_000_000_000  # R2 keeps this much for free; more isn't refused but billed
LINK_S = 2 * 86400  # a link signed at midnight still works for someone who keeps the page open past the next one
KEY_RE = re.compile(r"^[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*\.(webp|json\.gz)$")


class StorageError(RuntimeError):
    pass


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


class R2:
    name = "r2"

    def __init__(self, account: str, bucket: str, key_id: str, secret: str, http: httpx.AsyncClient | None = None):
        self.host = f"{account}.r2.cloudflarestorage.com"
        self.bucket, self.key_id, self.secret = bucket, key_id, secret
        self.http = http or httpx.AsyncClient(timeout=20)

    def _path(self, key: str) -> str:
        return quote(f"/{self.bucket}/{key}", safe="/-_.~")

    def _signature(self, method: str, path: str, query: str, headers: dict[str, str], payload: str, now: datetime) -> tuple[str, str]:
        """(scope, signature) of one request, AWS Signature V4 with R2's region "auto"."""
        stamp, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
        scope = f"{day}/auto/s3/aws4_request"
        names = sorted(headers)
        canonical = "\n".join([method, path, query, *[f"{n}:{headers[n]}" for n in names], "", ";".join(names), payload])
        to_sign = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
        k = _hmac(_hmac(_hmac(_hmac(f"AWS4{self.secret}".encode(), day), "auto"), "s3"), "aws4_request")
        return scope, hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()

    async def _send(self, method: str, key: str, body: bytes = b"", query: str = "") -> httpx.Response:
        now, path = datetime.now(timezone.utc), self._path(key) if key else f"/{self.bucket}"
        digest = hashlib.sha256(body).hexdigest()
        headers = {"host": self.host, "x-amz-content-sha256": digest, "x-amz-date": now.strftime("%Y%m%dT%H%M%SZ")}
        if method == "PUT":
            headers |= {"content-type": "image/webp" if key.endswith(".webp") else "application/gzip", "cache-control": "private, max-age=604800"}
        scope, sig = self._signature(method, path, query, headers, digest, now)
        auth = f"AWS4-HMAC-SHA256 Credential={self.key_id}/{scope}, SignedHeaders={';'.join(sorted(headers))}, Signature={sig}"
        try:
            return await self.http.request(method, f"https://{self.host}{path}{'?' + query if query else ''}", content=body or None,
                                           headers={**headers, "authorization": auth})
        except httpx.HTTPError as e:
            raise StorageError(f"R2 unreachable: {type(e).__name__}") from e

    async def put(self, key: str, data: bytes) -> None:
        r = await self._send("PUT", key, data)
        if r.status_code != 200:
            raise StorageError(f"R2 put {r.status_code}")

    async def get(self, key: str) -> bytes | None:
        r = await self._send("GET", key)
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise StorageError(f"R2 get {r.status_code}")
        return r.content

    async def delete(self, key: str) -> None:
        r = await self._send("DELETE", key)
        if r.status_code not in (200, 204, 404):
            raise StorageError(f"R2 delete {r.status_code}")

    async def used(self) -> int:
        """Bytes in the whole bucket: every page of its listing added up (1,000 files a request)."""
        total, token = 0, ""
        while True:
            # in the order of the signature: sorted by name
            r = await self._send("GET", "", query=(f"continuation-token={quote(token, safe='')}&" if token else "") + "list-type=2")
            if r.status_code != 200:
                raise StorageError(f"R2 list {r.status_code}")
            total += sum(map(int, re.findall(r"<Size>(\d+)</Size>", r.text)))
            more = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", r.text)
            if not more:
                return total
            token = unescape(more[1])

    def url(self, key: str) -> str:
        now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        path = self._path(key)
        cred = quote(f"{self.key_id}/{now:%Y%m%d}/auto/s3/aws4_request", safe="")
        query = (f"X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential={cred}&X-Amz-Date={now:%Y%m%dT%H%M%SZ}"
                 f"&X-Amz-Expires={LINK_S}&X-Amz-SignedHeaders=host")
        _, sig = self._signature("GET", path, query, {"host": self.host}, "UNSIGNED-PAYLOAD", now)
        return f"https://{self.host}{path}?{query}&X-Amz-Signature={sig}"


class Folder:
    """Development and tests: files next to the local database, served by the API itself."""

    name = "folder"

    def __init__(self, root: str | Path, public_url: str):
        self.root, self.public_url = Path(root), public_url.rstrip("/")

    def _file(self, key: str) -> Path:
        if not KEY_RE.match(key):
            raise StorageError("bad key")
        return self.root / key

    async def put(self, key: str, data: bytes) -> None:
        f = self._file(key)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)

    async def get(self, key: str) -> bytes | None:
        f = self._file(key)
        return f.read_bytes() if f.is_file() else None

    async def delete(self, key: str) -> None:
        f = self._file(key)
        f.unlink(missing_ok=True)
        try:
            f.parent.rmdir()  # the share's own folder, once it is empty
        except OSError:
            pass

    async def used(self) -> int:
        return sum(f.stat().st_size for f in self.root.rglob("*") if f.is_file())

    def url(self, key: str) -> str:
        return f"{self.public_url}/v1/discover/media/{key}"


def from_env(local_db: str | None, public_url: str) -> R2 | Folder | None:
    """R2 when its keys are set; a folder when the database is a local file; None = pictures can't be shared yet."""
    account = os.getenv("CF_R2_ACCOUNT_ID") or os.getenv("CF_ACCOUNT_ID")
    bucket, key_id, secret = (os.getenv(f"CF_R2_{n}", "").strip() for n in ("BUCKET", "ACCESS_KEY_ID", "SECRET_ACCESS_KEY"))
    if account and bucket and key_id and secret:
        return R2(account.strip(), bucket, key_id, secret)
    if local_db:
        return Folder(os.getenv("SENSEA_MEDIA_DIR") or f"{local_db}.media", public_url)
    return None
