"""Provider-independent instrument catalogue."""
from dataclasses import dataclass
from enum import StrEnum

class AssetClass(StrEnum):
    CRYPTO = "crypto"
    EQUITY = "equity"
    INDEX = "index"
    FX = "fx"
    COMMODITY = "commodity"

@dataclass(frozen=True)
class Instrument:
    id: str
    symbol: str
    name: str
    asset_class: AssetClass
    currency: str
    exchange: str | None = None

CRYPTO = tuple(Instrument("crypto:"+coin, symbol, name, AssetClass.CRYPTO, "SEK") for coin, symbol, name in (
    ("bitcoin","BTC","Bitcoin"), ("ethereum","ETH","Ethereum"), ("solana","SOL","Solana"),
    ("ripple","XRP","XRP"), ("cardano","ADA","Cardano")
))
CANDIDATES = (
    Instrument("equity:XSTO:VOLV-B","VOLV B","Volvo B",AssetClass.EQUITY,"SEK","XSTO"),
    Instrument("equity:XSTO:INVE-B","INVE B","Investor B",AssetClass.EQUITY,"SEK","XSTO"),
    Instrument("equity:XSTO:SAAB-B","SAAB B","Saab B",AssetClass.EQUITY,"SEK","XSTO"),
    Instrument("equity:XSTO:ERIC-B","ERIC B","Ericsson B",AssetClass.EQUITY,"SEK","XSTO"),
    Instrument("equity:XNAS:AAPL","AAPL","Apple",AssetClass.EQUITY,"USD","XNAS"),
    Instrument("equity:XNAS:MSFT","MSFT","Microsoft",AssetClass.EQUITY,"USD","XNAS"),
    Instrument("equity:XNAS:NVDA","NVDA","Nvidia",AssetClass.EQUITY,"USD","XNAS"),
    Instrument("equity:XNAS:TSLA","TSLA","Tesla",AssetClass.EQUITY,"USD","XNAS"),
    Instrument("index:XSTO:OMXS30","OMXS30","OMX Stockholm 30",AssetClass.INDEX,"SEK","XSTO"),
    Instrument("index:SPX","SPX","S&P 500",AssetClass.INDEX,"USD"),
    Instrument("index:NDX","NDX","Nasdaq 100",AssetClass.INDEX,"USD"),
    Instrument("fx:USD:SEK","USD/SEK","US dollar / Swedish krona",AssetClass.FX,"SEK"),
    Instrument("fx:EUR:SEK","EUR/SEK","Euro / Swedish krona",AssetClass.FX,"SEK"),
)
