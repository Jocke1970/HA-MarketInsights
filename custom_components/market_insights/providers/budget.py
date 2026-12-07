"""Shared conservative local request budget, not provider credit accounting."""
import asyncio
import time
from collections import deque
from .client import ProviderError

class RequestBudget:
    def __init__(self,clock=time.monotonic,sleep=asyncio.sleep):
        self.clock=clock
        self.sleep=sleep
        self.lock=asyncio.Lock()
        self.minute=deque()
        self.day=deque()
        self.blocked_until=0

    async def acquire(self,primary=False):
        while True:
            async with self.lock:
                now=self.clock()
                while self.minute and now-self.minute[0]>=60:
                    self.minute.popleft()
                while self.day and now-self.day[0]>=86400:
                    self.day.popleft()
                if len(self.day)>=(700 if primary else 600):
                    raise ProviderError("Local daily request budget exhausted")
                delay=max(0,self.blocked_until-now)
                limit=8 if primary else 6
                if len(self.minute)>=limit:
                    delay=max(delay,60-(now-self.minute[0]))
                if delay<=0:
                    self.minute.append(now)
                    self.day.append(now)
                    return
                if not primary or delay>65:
                    raise ProviderError("Local request budget busy")
            await self.sleep(delay+.05)

    def backoff(self):
        self.blocked_until=max(self.blocked_until,self.clock()+60)

def shared_budget(hass):
    key="market_insights_twelve_budget"
    if key not in hass.data:
        hass.data[key]=RequestBudget()
    return hass.data[key]
