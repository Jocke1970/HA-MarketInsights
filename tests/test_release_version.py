import json
import re
import unittest
from pathlib import Path

class ReleaseVersionTests(unittest.TestCase):
    def test_manifest_card_version_sync(self):
        root=Path(__file__).resolve().parents[1]/"custom_components"/"market_insights"
        version=json.loads((root/"manifest.json").read_text())["version"]
        card=(root/"www"/"market-insights-card.js").read_text()
        self.assertEqual(re.search(r'const MI_VERSION = "([^"]+)"',card).group(1),version)
        self.assertIn(f"MarketInsights Premium — {version}",card)

    def test_release_notes_include_manifest_version(self):
        repository=Path(__file__).resolve().parents[1]
        version=json.loads((repository/"custom_components"/"market_insights"/"manifest.json").read_text())["version"]
        notes=(repository/"docs"/"releases.md").read_text()
        self.assertRegex(notes,rf"(?m)^## {re.escape(version)}(?:\s|$)")
