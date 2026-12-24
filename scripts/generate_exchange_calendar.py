"""Generate MI_CALENDAR from exchange_calendars==4.13.4 for frontend use.

Install the pinned generator in an isolated environment. The integration itself
has no runtime dependency on it. Review generated dates against exchange
notices before updating and replace MI_CALENDAR and its date bounds together.
"""
import json
import exchange_calendars as xc
import pandas as pd

MARKETS = {'US': 'XNYS', 'SE': 'XSTO', 'DE': 'XETR', 'GB': 'XLON', 'JP': 'XTKS', 'HK': 'XHKG'}
assert xc.__version__ == '4.13.4', xc.__version__
result = {}
for key, name in MARKETS.items():
    calendar = xc.get_calendar(name, start='2026-01-01', end='2027-12-31')
    intervals = []
    for _, row in calendar.schedule.iterrows():
        def minute(value):
            return int(value.timestamp() // 60)
        if pd.notna(row['break_start']):
            intervals.extend([[minute(row['open']), minute(row['break_start'])],
                              [minute(row['break_end']), minute(row['close'])]])
        else:
            intervals.append([minute(row['open']), minute(row['close'])])
    result[key] = intervals
print('const MI_CALENDAR=' + json.dumps(result, separators=(',', ':')) + ';')
