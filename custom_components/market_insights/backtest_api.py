"""Authenticated, bounded recorded-data laboratory; no championship writes."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from homeassistant.components.http import HomeAssistantView
from .const import DOMAIN
from .backtest_lab import run, list_reports, load_report, validate

class BacktestView(HomeAssistantView):
    url = "/api/market_insights/backtests"
    name = "api:market_insights:backtests"
    requires_auth = True

    def coordinator(self, request):
        hass = request.app["hass"]
        entries = [e for e in hass.config_entries.async_entries(DOMAIN)
                   if e.state.value == "loaded" and getattr(e, "runtime_data", None)]
        return hass, entries[0].runtime_data if len(entries) == 1 else None

    async def get(self, request):
        hass, coordinator = self.coordinator(request)
        if coordinator is None:
            return self.json({"error":"MarketInsights not loaded"}, status_code=503)
        try:
            if "id" in request.query:
                result = await hass.async_add_executor_job(load_report, coordinator.store.path.parent, request.query["id"])
            else:
                result = await hass.async_add_executor_job(list_reports, coordinator.store.path.parent)
            return self.json(result)
        except (ValueError, FileNotFoundError):
            return self.json({"error":"Report not found"}, status_code=404)
        except (OSError, RuntimeError):
            return self.json({"error":"Report storage unavailable"}, status_code=503)

    async def post(self, request):
        hass, coordinator = self.coordinator(request)
        if coordinator is None:
            return self.json({"error":"MarketInsights not loaded"}, status_code=503)
        try:
            body = await request.json()
            args = validate(body, coordinator.all_coins, datetime.now(timezone.utc))
        except (ValueError, KeyError, TypeError, InvalidOperation, OverflowError):
            return self.json({"error":"Invalid inputs: select enabled coins, UTC quarter-hour boundaries, max 7 days, valid policy"}, status_code=400)
        lock = hass.data.setdefault("market_insights_backtest_lock", asyncio.Lock())
        if lock.locked():
            return self.json({"error":"Another backtest is running"}, status_code=409)
        async with lock:
            # Keep the lock until the worker finishes, even if the HTTP client disconnects.
            task = asyncio.ensure_future(hass.async_add_executor_job(run, coordinator.store, *args))
            try:
                result = await asyncio.shield(task)
            except asyncio.CancelledError:
                await task
                raise
            except ValueError:
                return self.json({"error":"No recorded data or invalid replay inputs"}, status_code=400)
            except (OSError, RuntimeError):
                return self.json({"error":"Backtest storage or execution failed"}, status_code=503)
            return self.json(result)
