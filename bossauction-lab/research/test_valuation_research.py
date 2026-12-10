import unittest
from datetime import date
from valuation_research import evaluate, percentile, RIGHTS
LOT={"id":"onbid:DEMO","source":"ONBID_OFFICIAL","area_m2":84}
COMPS=[{"source":"MOLIT_OFFICIAL","verified":True,"source_id":str(i),
       "price_krw":(480+i*5)*1000000,"area_m2":84,"contract_date":"2026-09-01"}
       for i in range(7)]
ASOF=date(2026,12,11)

class ResearchTests(unittest.TestCase):
    def test_no_data(self):
        self.assertIsNone(evaluate(LOT,[],ASOF)["valuation_krw"])
    def test_rights_gate(self):
        self.assertIsNone(evaluate(LOT,COMPS,ASOF)["research_ceiling_krw"])
    def test_complete_research_without_bidding(self):
        v=evaluate(LOT,COMPS,ASOF,rights={k:"VERIFIED_CLEAR" for k in RIGHTS},
                   costs={k:1000000 for k in ("acquisition","repairs","eviction","carrying","taxes")},
                   notice_verified=True,building_verified=True,liquidity_verified=True)
        self.assertEqual(v["status"],"RESEARCH_ONLY_READY")
        self.assertFalse(v["auto_bid"])
        self.assertIsNone(v["investment_recommendation"])
    def test_unverified_comps(self):
        bad=[dict(x,verified=False) for x in COMPS]
        self.assertEqual(evaluate(LOT,bad,ASOF)["comparables_verified"],0)
    def test_future_comps(self):
        bad=[dict(x,contract_date="2027-01-01") for x in COMPS]
        self.assertEqual(evaluate(LOT,bad,ASOF)["comparables_verified"],0)
    def test_source_isolation(self):
        history=[dict(source="COURT",property_type="APT",region="SEOUL",metric="ratio",value=i) for i in range(30)]
        v=dict(source="ONBID",property_type="APT",region="SEOUL",metric="ratio",value=12)
        self.assertEqual(percentile(v,history)["status"],"INSUFFICIENT_HISTORY")
    def test_history_percentile(self):
        history=[dict(source="ONBID",property_type="APT",region="SEOUL",metric="ratio",value=i) for i in range(24)]
        v=dict(source="ONBID",property_type="APT",region="SEOUL",metric="ratio",value=12)
        self.assertAlmostEqual(percentile(v,history)["percentile"],52.1)
if __name__=="__main__":unittest.main()
