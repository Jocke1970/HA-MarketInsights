import json
import re
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from custom_components.market_insights.analysis.daily_equity import assess_daily
from custom_components.market_insights.market_registry import INTERNATIONAL_LISTINGS
from custom_components.market_insights.swedish_sessions import SESSIONS, previous_daily_session

UTC = timezone.utc

class SwedishScheduleTests(unittest.TestCase):
    def test_calendar_matches_card(self):
        path = Path(__file__).resolve().parents[1] / 'custom_components/market_insights/www/market-insights-card.js'
        raw = re.search(r'const MI_CALENDAR=(\{[^\n]+\});', path.read_text()).group(1)
        self.assertEqual(list(map(list, SESSIONS)), json.loads(raw)['SE'])

    def test_holiday_and_next_session(self):
        monday = datetime(2026, 12, 28, 21, tzinfo=UTC)
        self.assertEqual(previous_daily_session(monday).isoformat(), '2026-12-23')
        self.assertEqual(previous_daily_session(monday + timedelta(days=1)).isoformat(), '2026-12-28')
        self.assertIsNone(previous_daily_session(datetime(2028, 1, 2, tzinfo=UTC)))

    def test_holiday_ready_missing_session_stale(self):
        listing = INTERNATIONAL_LISTINGS['VOLV-B.ST']
        day = datetime(2026, 12, 23).date()
        days = []
        while len(days) < 60:
            if day.weekday() < 5:
                days.append(day.isoformat())
            day -= timedelta(days=1)
        history = {'symbol': listing.provider_symbol, 'source': 'easy_stock', 'currency': 'SEK', 'timeframe': '1d',
                   'points': [{'date': d, 'close': 100 + i} for i, d in enumerate(reversed(days))]}
        monday = datetime(2026, 12, 28, 21, tzinfo=UTC)
        self.assertEqual(assess_daily(history, monday, listing=listing)['status'], 'ready')
        self.assertEqual(assess_daily(history, monday + timedelta(days=1), listing=listing)['status'], 'stale')
        history['points'].append({'date':'2026-12-28', 'close':161})
        self.assertEqual(assess_daily(history, monday + timedelta(days=1), listing=listing)['status'], 'ready')

if __name__ == '__main__':
    unittest.main()
