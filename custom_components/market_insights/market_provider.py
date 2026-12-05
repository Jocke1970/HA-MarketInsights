"""Contract for independent, read-only market collectors."""
from typing import Protocol, Sequence
from .instruments import Instrument
from .models import Quote

class MarketProvider(Protocol):
    async def collect(self, instruments: Sequence[Instrument]) -> list[Quote]:
        """Return timestamped observations in the declared quote currency."""
