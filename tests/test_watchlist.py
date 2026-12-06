import unittest
from custom_components.market_insights.watchlist import normalize,valid_id
class WatchlistTests(unittest.TestCase):
    def test_isolation(self):
        core=["bitcoin"]
        row={"id":"polyhedra-network","symbol":"zkj","name":"Polyhedra Network"}
        self.assertEqual(normalize([row],core)["polyhedra-network"]["symbol"],"ZKJ")
        self.assertEqual(core,["bitcoin"])
        for rows in ([row,row],[{**row,"id":"bitcoin"}],[{**row,"id":"../secret"}]):
            with self.assertRaises(ValueError):
                normalize(rows,core)
