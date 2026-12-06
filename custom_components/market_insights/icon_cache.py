"""Bounded local raster icon cache. Never expose upstream credentials to the browser."""
import asyncio
import logging
import time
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
    return len(data)>=33 and len(data)<=MAX_BYTES and data[:8]==b"\x89PNG\r\n\x1a\n" and data[12:16]==b"IHDR" and all(0<int.from_bytes(data[i:i+4],"big")<=512 for i in (16,20))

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
        import aiohttp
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
                    self.retry[coin]=time.monotonic()+RETRY
                    url=await self.client.coin_icon(coin)
                    if not safe_url(url):
                        continue
                    async with self.client.session.get(url,timeout=aiohttp.ClientTimeout(total=10),allow_redirects=False) as response:
                        if response.status!=200 or response.content_type!="image/png":
                            continue
                        data=bytearray()
                        async for chunk in response.content.iter_chunked(8192):
                            data.extend(chunk)
                            if len(data)>MAX_BYTES:
                                break
                        if len(data)<=MAX_BYTES:
                            await hass.async_add_executor_job(self.save,coin,bytes(data))
                except Exception:
                    _LOGGER.debug("Icon cache unavailable for %s",coin)
                await asyncio.sleep(2)
                # One missing icon per collection to bound provider budget.
                break
