"""Bounded local raster icon cache. Never expose upstream credentials to the browser."""
import asyncio
import logging
import time
import zlib
from pathlib import Path
from urllib.parse import urlsplit
from .watchlist import valid_id

_LOGGER=logging.getLogger(__name__)
MAX_BYTES=128*1024
MAX_ICONS=128
HOSTS={"coin-images.coingecko.com","assets.coingecko.com"}
RETRY=86400

def safe_url(url):
    if not isinstance(url,str) or len(url)>1024:
        return False
    try:
        p=urlsplit(url)
        return p.scheme=="https" and p.netloc in HOSTS and p.path.startswith("/") and p.path.lower().endswith(".png")
    except ValueError:
        return False

def valid_png(data):
    """Check bounded PNG chunk framing, CRCs, dimensions and terminal IEND."""
    if not 45<=len(data)<=MAX_BYTES or data[:8]!=b"\x89PNG\r\n\x1a\n":
        return False
    pos=8
    seen_data=False
    while pos+12<=len(data):
        size=int.from_bytes(data[pos:pos+4],"big")
        end=pos+12+size
        if end>len(data):
            return False
        kind=data[pos+4:pos+8]
        body=data[pos+8:end-4]
        if zlib.crc32(kind+body)!=int.from_bytes(data[end-4:end],"big"):
            return False
        if pos==8:
            if kind!=b"IHDR" or size!=13 or not all(0<int.from_bytes(body[i:i+4],"big")<=512 for i in (0,4)):
                return False
            if body[10:12]!=b"\x00\x00" or body[12] not in (0,1):
                return False
        elif kind==b"IHDR":
            return False
        if kind==b"IDAT" and size:
            seen_data=True
        if kind==b"IEND":
            return seen_data and size==0 and end==len(data)
        pos=end
    return False


class IconCache:
    def __init__(self,directory,client):
        self.path=Path(directory)/"icons"
        self.client=client
        self.retry={}
        self.lock=asyncio.Lock()

    def save(self,coin,data):
        if not valid_id(coin) or not valid_png(data):
            return False
        self.path.mkdir(parents=True,exist_ok=True)
        target=self.path/(coin+".png")
        files=sorted(self.path.glob("*.png"),key=lambda p:p.stat().st_mtime)
        while len(files)>=MAX_ICONS and not target.exists():
            files.pop(0).unlink(missing_ok=True)
        tmp=target.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)
        return True

    async def ensure(self,hass,coins):
        if self.lock.locked():
            return
        async with self.lock:
            for coin in coins:
                if not valid_id(coin):
                    continue
                try:
                    if await hass.async_add_executor_job((self.path/(coin+".png")).is_file):
                        continue
                    if time.monotonic()<self.retry.get(coin,0):
                        continue
                except OSError:
                    return
                self.retry[coin]=time.monotonic()+RETRY
                try:
                    await self.fetch_one(hass,coin)
                except Exception:
                    _LOGGER.debug("Icon cache unavailable for %s",coin)
                return

    async def fetch_one(self,hass,coin):
        import aiohttp
        url=await self.client.coin_icon(coin)
        if not safe_url(url):
            return
        async with self.client.session.get(url,timeout=aiohttp.ClientTimeout(total=10),allow_redirects=False) as response:
            if response.status!=200 or response.content_type!="image/png":
                return
            data=bytearray()
            async for chunk in response.content.iter_chunked(8192):
                data.extend(chunk)
                if len(data)>MAX_BYTES:
                    return
            await hass.async_add_executor_job(self.save,coin,bytes(data))
