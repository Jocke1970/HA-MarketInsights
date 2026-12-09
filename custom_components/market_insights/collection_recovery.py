"""Bounded recovery of live polling, never synthesize past quotes."""
import asyncio
from datetime import datetime, timezone
from .providers.client import ProviderError

async def collect_live(client,coins,*,clock=lambda:datetime.now(timezone.utc),sleep=asyncio.sleep,on_retry=None):
    # One retry only for transient transport failure. Never retry auth or
    # rate limits; provider errors may already have consumed API credits.
    try:
        return await client.fetch(coins,include_usd=True)
    except ProviderError as exc:
        if str(exc)!="CoinGecko request or decoding failed":
            raise
        if on_retry is not None:
            on_retry()
        await sleep(5)
        return await client.fetch(coins,include_usd=True)
