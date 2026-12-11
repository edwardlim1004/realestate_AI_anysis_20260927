import re
import unittest
from pathlib import Path
from html.parser import HTMLParser

BASE=Path(__file__).resolve().parents[1]
INDEX=(BASE/"dashboard-v2/index.html").read_text(encoding="utf-8")
LEGACY=(BASE/"ver1/index.html").read_text(encoding="utf-8")
CSS=(BASE/"dashboard-v2/styles.css").read_text(encoding="utf-8")

class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[]
        self.ids=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a: self.ids.append(a["id"])
        if tag=="a": self.links.append(a.get("href",""))

class ParityTest(unittest.TestCase):
    def test_core_v2_ids_remain(self):
        parser=Parser();parser.feed(INDEX)
        for name in ("dashboard","cityTabs","district","kindTabs","from","to","apply",
                     "summary","historyChart","emptyChart","contractRows","qualityBadge"):
            self.assertIn(name,parser.ids)
    def test_all_six_legacy_features_resolve(self):
        p=Parser();p.feed(INDEX)
        old=Parser();old.feed(LEGACY)
        for anchor in ("regional","valuation","risk","regional-map","economy"):
            self.assertIn("../ver1/#"+anchor,p.links)
            self.assertIn(anchor,old.ids)
        self.assertIn("#contracts",p.links)  # v2 native transaction detail
        self.assertIn("transactions",old.ids)  # ver1 preserved too
    def test_research_links_survive(self):
        p=Parser();p.feed(INDEX)
        self.assertIn("../long-term-value/",p.links)
        self.assertIn("../liquidity-research/",p.links)
    def test_mobile_navigation_and_accessibility(self):
        self.assertIn("v2-mobile-nav",INDEX)
        self.assertIn("모바일 빠른 이동",INDEX)
        self.assertIn("skip-link",INDEX)
        self.assertIn("env(safe-area-inset-bottom)",CSS)
        self.assertIn("@media(max-width:760px)",CSS)
    def test_existing_js_not_rewritten(self):
        self.assertIn('src="app.js?',INDEX)
        self.assertIn('src="../data.js"',INDEX)
    def test_html_open_close(self):
        for tag in ("main","nav","section"):
            self.assertEqual(len(re.findall("<"+tag+r"(?=\s|>)",INDEX)),
                             len(re.findall("</"+tag+">",INDEX)))

if __name__=="__main__":
    unittest.main()
