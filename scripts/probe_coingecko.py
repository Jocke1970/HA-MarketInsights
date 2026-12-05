"""Run from repository root: python -m scripts.probe_coingecko."""
import getpass
import os
from pathlib import Path
from custom_components.market_insights.providers.client import CoinGeckoClient, ProviderError
from custom_components.market_insights.storage import QuoteStore

def main():
    key = os.environ.get("COINGECKO_API_KEY") or getpass.getpass("CoinGecko Demo API key: ")
    try:
        quotes = CoinGeckoClient(key).fetch(["bitcoin","ethereum","solana","ripple","cardano"])
    except (ProviderError, ValueError) as exc:
        raise SystemExit(str(exc)) from None
    store = QuoteStore(Path("market_insights"))
    print(f"Inserted {store.append(quotes)} observations")
    for quote in quotes:
        print(quote.instrument_id, quote.price, quote.currency, quote.observed_at.isoformat())

if __name__ == "__main__":
    main()
