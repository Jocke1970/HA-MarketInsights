import unittest
from pathlib import Path
import hashlib
import struct

class BrandTests(unittest.TestCase):
    def test_approved_png(self):
        root=Path(__file__).resolve().parents[1]/"custom_components"/"market_insights"
        data=(root/"brand"/"icon.png").read_bytes()
        self.assertEqual(data[:8],b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II",data[16:24]),(128,128))
        self.assertEqual(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest(),"6e531c449714f5b8e11345bef294b3d78f031009")
        self.assertIn("/market_insights/brand.png",(root/"www"/"market-insights-card.js").read_text())
        self.assertIn("/market_insights/brand.png",(root/"frontend.py").read_text())
