"""Long-only simulated portfolios. No broker or exchange order interface."""
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_DOWN, ROUND_UP, localcontext
from .analysis.signals import Action

D = Decimal
ZERO = D("0")
CENT = D("0.01")
UNIT = D("0.00000001")
VERSION = "1.0.0"

def money(v):
    return v.quantize(CENT, rounding=ROUND_DOWN)

def iso(t):
    if t.utcoffset() is None:
        raise ValueError("Timezone-aware timestamp required")
    return t.astimezone(timezone.utc).isoformat(timespec="microseconds")

@dataclass(frozen=True)
class Policy:
    initial_cash: Decimal = D("10000")
    allocation_pct: Decimal = D("20")
    fee_bps: Decimal = D("10")
    spread_bps: Decimal = D("20")
    min_trade: Decimal = D("50")
    def __post_init__(self):
        for v in asdict(self).values():
            if not isinstance(v,Decimal) or not v.is_finite() or v<0:
                raise ValueError("Invalid portfolio policy")
        if not (0<self.initial_cash<=D("1000000000") and self.initial_cash==money(self.initial_cash)
                and 0<self.allocation_pct<=100 and self.fee_bps<=1000 and self.spread_bps<=1000
                and self.min_trade>=CENT):
            raise ValueError("Invalid portfolio policy bounds")

@dataclass(frozen=True)
class Position:
    instrument: str
    source: str
    quantity: Decimal
    cost_basis: Decimal

@dataclass(frozen=True)
class Portfolio:
    cash: Decimal
    positions: tuple[Position,...] = ()
    realized_pnl: Decimal = ZERO
    fees_paid: Decimal = ZERO
    last_execution_at: str | None = None

@dataclass(frozen=True)
class Execution:
    status: str
    reason: str
    instrument: str
    action: str
    executed_at: str
    quantity: Decimal = ZERO
    reference_price: Decimal | None = None
    execution_price: Decimal | None = None
    gross: Decimal = ZERO
    fee: Decimal = ZERO
    cash_delta: Decimal = ZERO
    realized_pnl: Decimal = ZERO

@dataclass(frozen=True)
class Valuation:
    cash: Decimal
    market_value: Decimal | None
    equity: Decimal | None
    unrealized_pnl: Decimal | None
    realized_pnl: Decimal
    fees_paid: Decimal
    return_pct: Decimal | None
    missing: tuple[str,...]

def initial(policy):
    return Portfolio(policy.initial_cash)

def execute(state, policy, signal, quote, as_of):
    """Apply one intent using a later observed quote, within 30 minutes."""
    with localcontext() as ctx:
        ctx.prec=40
        return _execute(state,policy,signal,quote,as_of)

def _execute(state,policy,signal,quote,as_of):
    now=iso(as_of)
    decision=datetime.fromisoformat(signal.decision_at)
    if decision.utcoffset() is None or decision>as_of:
        raise ValueError("Invalid decision timestamp")
    if not signal.simulation_only or signal.currency!="SEK" or not signal.instrument.startswith("crypto:"):
        raise ValueError("Simulation-only SEK crypto portfolio")
    if state.last_execution_at and now<state.last_execution_at:
        raise ValueError("Out-of-order execution")
    def skip(reason):
        return state,Execution("skipped",reason,signal.instrument,str(signal.action),now)
    if signal.action not in (Action.BUY,Action.SELL) or signal.strategy=="cash_only":
        return skip("non_trade_signal")
    if as_of-decision>timedelta(minutes=30):
        return skip("expired_signal")
    if quote is None or (quote.instrument_id,quote.currency,quote.source)!=(signal.instrument,signal.currency,signal.source):
        return skip("missing_matching_quote")
    if quote.observed_at<=decision or not quote.is_fresh(as_of,timedelta(minutes=30)):
        return skip("quote_not_eligible")
    held=next((x for x in state.positions if x.instrument==signal.instrument),None)
    if held and held.source!=signal.source:
        return skip("source_mismatch")
    spread=policy.spread_bps/D("20000")
    fee_rate=policy.fee_bps/D("10000")
    realized=ZERO
    positions=list(state.positions)
    if signal.action==Action.BUY:
        if held:
            return skip("already_holding")
        budget=min(state.cash,money(policy.initial_cash*policy.allocation_pct/100))
        price=quote.price*(1+spread)
        # Reserve one cent for upward fee rounding.
        qty=((budget-CENT)/(price*(1+fee_rate))).quantize(UNIT,rounding=ROUND_DOWN) if budget>CENT else ZERO
        gross=(qty*price).quantize(CENT,rounding=ROUND_UP)
        fee=(gross*fee_rate).quantize(CENT,rounding=ROUND_UP)
        if qty<=0 or gross<policy.min_trade or gross+fee>state.cash:
            return skip("insufficient_budget")
        delta=-(gross+fee)
        positions.append(Position(signal.instrument,signal.source,qty,-delta))
    else:
        if not held or signal.strategy=="buy_hold":
            return skip("no_sellable_position")
        qty=held.quantity
        price=quote.price*(1-spread)
        gross=money(qty*price)
        fee=(gross*fee_rate).quantize(CENT,rounding=ROUND_UP)
        delta=gross-fee
        if delta<=0:
            return skip("proceeds_below_precision")
        realized=delta-held.cost_basis
        positions.remove(held)
    updated=Portfolio(state.cash+delta,tuple(sorted(positions,key=lambda p:p.instrument)),
                      state.realized_pnl+realized,state.fees_paid+fee,now)
    return updated,Execution("filled","virtual_fill",signal.instrument,str(signal.action),now,qty,
                            quote.price,price,gross,fee,delta,realized)

def value(state,policy,quotes,as_of):
    """Mark positions at fresh reference quotes; never value missing data as zero."""
    iso(as_of)
    with localcontext() as ctx:
        ctx.prec=40
        marks={}
        for q in quotes:
            if q.currency=="SEK" and q.is_fresh(as_of,timedelta(minutes=30)):
                key=(q.instrument_id,q.source)
                old=marks.get(key)
                if old is None or (q.observed_at,q.received_at)>(old.observed_at,old.received_at):
                    marks[key]=q
        missing=tuple(p.instrument for p in state.positions if (p.instrument,p.source) not in marks)
        if missing:
            return Valuation(state.cash,None,None,None,state.realized_pnl,state.fees_paid,None,missing)
        market=sum((money(p.quantity*marks[(p.instrument,p.source)].price) for p in state.positions),ZERO)
        equity=state.cash+market
        basis=sum((p.cost_basis for p in state.positions),ZERO)
        return Valuation(state.cash,market,equity,market-basis,state.realized_pnl,state.fees_paid,
                         (equity/policy.initial_cash-1)*100,())
