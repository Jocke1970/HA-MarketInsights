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


# Provider observation time, never polling time, identifies the quarter.
QUARTER_SECONDS = 900
POLL_OFFSET_MINUTES = 5
POLL_MINUTES = (5, 20, 35, 50)
BUCKET_RETRY_DELAY = 60
MAX_EXTRA_PER_24H = 8

def quarter_start(stamp):
    return int(stamp.timestamp()) // QUARTER_SECONDS * QUARTER_SECONDS

def missing_current_bucket(quotes, coins, bucket):
    present = {q.instrument_id.removeprefix("crypto:") for q in quotes
               if q.currency == "SEK" and quarter_start(q.observed_at) == bucket}
    return sorted(set(coins) - present)

class ExtraRequestBudget:
    """Local rolling cap across entry reloads; resets on HA restart."""
    def __init__(self, clock=None, limit=MAX_EXTRA_PER_24H):
        from collections import deque
        from time import monotonic
        self.clock = clock or monotonic
        self.limit = limit
        self.attempts = deque()

    def reserve(self):
        now = self.clock()
        while self.attempts and now - self.attempts[0] >= 86400:
            self.attempts.popleft()
        if len(self.attempts) >= self.limit:
            return False
        self.attempts.append(now)
        return True

def shared_extra_budget(hass):
    return hass.data.setdefault("market_insights_crypto_extra_budget", ExtraRequestBudget())

def live_snapshot(quotes):
    """Newest observed SEK per instrument, matched USD from same receipt."""
    primary = {}
    usd = {}
    for q in quotes:
        if q.currency == "USD":
            usd.setdefault((q.instrument_id, q.observed_at, q.received_at), q)
        elif q.currency == "SEK":
            old = primary.get(q.instrument_id)
            if old is None or q.observed_at > old.observed_at:
                primary[q.instrument_id] = q
    return primary, {key: usd[(key,q.observed_at,q.received_at)]
                     for key,q in primary.items()
                     if (key,q.observed_at,q.received_at) in usd}

async def collect_bucket(client, coins, budget, *, clock=lambda:datetime.now(timezone.utc),
                         sleep=asyncio.sleep, evidence=None, on_retry=None):
    """One extra request at most, within the original polling quarter.

    Preserve valid first-response quotes if recovery fails. Transport and
    bucket retry share the same allowance. Never retry auth or rate limit.
    """
    from .collection_diagnostics import failure_reason
    info = evidence if evidence is not None else {}
    target = quarter_start(clock())
    info.update({"target_bucket": datetime.fromtimestamp(target,timezone.utc).isoformat(),
                 "retry_reason": None, "retry_status": "not_needed"})
    first_error = None
    try:
        quotes = list(await client.fetch(coins,include_usd=True))
    except ProviderError as exc:
        if str(exc) != "CoinGecko request or decoding failed":
            raise
        first_error = exc
        quotes = []
    missing = missing_current_bucket(quotes,coins,target)
    info["initial_missing_bucket_coins"] = missing
    info["remaining_missing_bucket_coins"] = missing
    if not missing and first_error is None:
        return quotes
    reason = "transport_or_decode" if first_error is not None else "missing_current_bucket"
    delay = 5 if first_error is not None else BUCKET_RETRY_DELAY
    info["retry_reason"] = reason
    # Reserve time for 15-second HTTP timeout and margin.
    def fits(wait=0):
        now = clock().timestamp()
        return target <= now and now + wait + 20 < target + QUARTER_SECONDS
    if not fits(delay):
        info["retry_status"] = "skipped_deadline"
    else:
        await sleep(delay)
        if not fits():
            info["retry_status"] = "skipped_deadline"
        elif not budget.reserve():
            info["retry_status"] = "skipped_budget"
        else:
            if on_retry is not None:
                on_retry()
            try:
                extra = await client.fetch(coins,include_usd=True)
            except ProviderError as exc:
                info["retry_status"] = "failed"
                info["retry_failure"] = ("authentication" if str(exc).startswith("CoinGecko HTTP 401")
                                         else failure_reason(exc,"provider"))
                if not quotes:
                    raise
            else:
                quotes.extend(extra)
                info["retry_status"] = "ok"
                info["remaining_missing_bucket_coins"] = missing_current_bucket(quotes,coins,target)
    if first_error is not None and not quotes:
        raise first_error
    return quotes
