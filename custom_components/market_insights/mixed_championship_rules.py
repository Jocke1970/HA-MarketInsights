"""Experimental mixed-universe championship rules; no runtime or orders.

These pure helpers express a candidate rule set. They do not register or start
any season, write portfolio data, or alter the crypto-only competition.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_DOWN

CENT = Decimal('0.01')
ZERO = Decimal('0')
VERSION = 'mixed-rules-0.1.0'


def _money(amount):
    if not isinstance(amount, Decimal) or not amount.is_finite() or amount < ZERO:
        raise ValueError('Expected nonnegative finite Decimal SEK')
    try:
        rounded = amount.quantize(CENT)
    except ArithmeticError as exc:
        raise ValueError('Invalid SEK amount') from exc
    if rounded != amount:
        raise ValueError('Expected whole SEK cents')
    return rounded


def _aware(stamp):
    return isinstance(stamp, datetime) and stamp.utcoffset() is not None


@dataclass(frozen=True, order=True)
class Participant:
    instrument_id: str
    source: str
    asset_class: str

    def __post_init__(self):
        if not isinstance(self.instrument_id,str) or not isinstance(self.source,str) or not self.source.strip() or self.source != self.source.strip():
            raise ValueError('Missing source or instrument')
        prefixes={'equity':('equity:XNAS:','equity:XSTO:'),'crypto':('crypto:',)}
        if not any(self.instrument_id.startswith(p) and len(self.instrument_id)>len(p) for p in prefixes.get(self.asset_class,())):
            raise ValueError('Unsupported championship instrument')


@dataclass(frozen=True)
class PlannedBudget:
    instrument_id: str
    source: str
    asset_class: str
    amount_sek: Decimal


@dataclass(frozen=True)
class MixedRules:
    """Immutable candidate universe. Every strategy starts with cash only."""
    universe: tuple[Participant,...]
    initial_cash: Decimal = Decimal('10000.00')
    fee_bps: Decimal = Decimal('10')
    spread_bps: Decimal = Decimal('20')
    minimum_trade: Decimal = Decimal('50.00')
    position_cap_pct: Decimal = Decimal('20')

    def __post_init__(self):
        _money(self.initial_cash)
        _money(self.minimum_trade)
        if self.initial_cash<=0 or self.minimum_trade<CENT:
            raise ValueError('Invalid cash or minimum trade')
        for value in (self.fee_bps,self.spread_bps,self.position_cap_pct):
            if not isinstance(value,Decimal) or not value.is_finite():
                raise ValueError('Invalid percentage')
        if not (ZERO<=self.fee_bps<=1000 and ZERO<=self.spread_bps<=1000 and ZERO<self.position_cap_pct<=100):
            raise ValueError('Invalid costs or position cap')
        if not isinstance(self.universe,(tuple,list)) or not all(isinstance(p,Participant) for p in self.universe):
            raise ValueError('Invalid universe')
        assets=tuple(sorted(self.universe))
        if len({p.instrument_id for p in assets}) != len(assets):
            raise ValueError('Duplicate instrument')
        if {p.asset_class for p in assets}!={'equity','crypto'}:
            raise ValueError('Both stocks and crypto required')
        object.__setattr__(self,'universe',assets)

    def initial_state(self):
        return {'cash':self.initial_cash, 'positions':()}

    def buy_hold_target(self):
        """Target budgets including transaction costs; these are not fills."""
        equity=(self.initial_cash * Decimal('0.70')).quantize(CENT,rounding=ROUND_DOWN)
        return {'equity':equity, 'crypto':self.initial_cash-equity}

    def buy_hold_budgets(self):
        """Split each class equally, distributing cent remainders deterministically."""
        result=[]
        for kind,total in self.buy_hold_target().items():
            group=[p for p in self.universe if p.asset_class==kind]
            cents=int(total/CENT)
            base,remainder=divmod(cents,len(group))
            if base*CENT<self.minimum_trade:
                raise ValueError('Buy & Hold budget below minimum trade')
            for i,p in enumerate(group):
                result.append(PlannedBudget(p.instrument_id,p.source,kind,Decimal(base+(i<remainder))*CENT))
        return tuple(result)

    def active_buy_budgets(self, cash, marked_equity, eligible_ids, holdings):
        """Split available cash equally between simultaneous eligible signals.

        Each new position is limited to 20% of current marked equity. Existing
        holdings are not topped up. No 70/30 split, sale, fill, or rebalance is
        implied. This planning function requires a complete marked portfolio.
        """
        cash=_money(cash);marked_equity=_money(marked_equity)
        if cash>marked_equity or marked_equity==ZERO:
            raise ValueError('Incomplete portfolio valuation')
        if not isinstance(eligible_ids,(set,frozenset,list,tuple)) or not isinstance(holdings,(set,frozenset,list,tuple)):
            raise ValueError('Invalid signals or holdings')
        universe={p.instrument_id:p for p in self.universe}
        eligible=list(eligible_ids);owned=set(holdings)
        if len(set(eligible))!=len(eligible) or set(eligible)-universe.keys() or owned-universe.keys():
            raise ValueError('Invalid instrument identity')
        candidates=sorted(set(eligible)-owned)
        if not candidates or cash<self.minimum_trade:
            return ()
        cap=(marked_equity*self.position_cap_pct/Decimal(100)).quantize(CENT,rounding=ROUND_DOWN)
        # Equalise by cents and leave any amount above the cap as cash.
        spend=min(cash,cap*len(candidates));cents=int(spend/CENT)
        base,remainder=divmod(cents,len(candidates))
        if Decimal(base)*CENT<self.minimum_trade:
            return ()
        return tuple(PlannedBudget(i,universe[i].source,universe[i].asset_class,
                                   Decimal(base+(n<remainder))*CENT)
                     for n,i in enumerate(candidates))


def snapshot_configured_universe(options, core_coins):
    """Take a configuration snapshot, not a launch or source verification."""
    from .const import CONF_TWELVE_KEY
    from .market_registry import enabled_international
    from .stock_watchlist import active_symbols
    if not isinstance(options,dict) or not isinstance(core_coins,(tuple,list)):
        raise ValueError('Invalid configuration')
    result=[Participant('crypto:'+coin,'coingecko','crypto') for coin in core_coins if isinstance(coin,str) and coin]
    if len(result)!=len(core_coins):
        raise ValueError('Invalid crypto configuration')
    if options.get(CONF_TWELVE_KEY,'').strip():
        result.extend(Participant('equity:XNAS:'+symbol,'twelve_data','equity') for symbol in active_symbols(options) if '/' not in symbol)
    result.extend(Participant(listing.instrument_id,'easy_stock','equity') for listing in enabled_international(options) if listing.market_id=='SE')
    return tuple(sorted(result))


def opening_blockers(rules, snapshots, now, max_age=timedelta(minutes=30)):
    """Fail closed unless caller provides fresh, verified quote/session evidence.

    `tradable` must be actual provider/session evidence, not a weekday schedule.
    `conversion_ready` means causal SEK valuation evidence has been verified.
    These flags are caller assertions; this helper does not establish them.
    """
    if not isinstance(rules,MixedRules) or not _aware(now) or not isinstance(max_age,timedelta) or max_age<=timedelta(0) or not isinstance(snapshots,dict):
        raise ValueError('Invalid opening inputs')
    blocked=[]
    for p in rules.universe:
        row=snapshots.get(p.instrument_id)
        reason=None
        if not isinstance(row,dict) or row.get('source')!=p.source:
            reason='missing_or_mismatched_quote'
        elif row.get('identity_verified') is not True:
            reason='identity_unverified'
        elif p.asset_class=='equity' and row.get('tradable') is not True:
            reason='market_not_confirmed_open'
        elif row.get('conversion_ready') is not True:
            reason='sek_conversion_unavailable'
        else:
            observed,received,price=row.get('observed_at'),row.get('received_at'),row.get('price_sek')
            if (not _aware(observed) or not _aware(received) or observed>received or received>now or now-observed>max_age
                or not isinstance(price,Decimal) or not price.is_finite() or price<=0):
                reason='stale_or_invalid_quote'
        if reason:
            blocked.append((p.instrument_id,reason))
    return tuple(blocked)
