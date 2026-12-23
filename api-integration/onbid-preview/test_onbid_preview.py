import json
import tempfile
import unittest
from pathlib import Path
from onbid_preview import ContractError, normalized, snapshot, main
T="2026-12-10T00:00:00+00:00"
class CollectorTests(unittest.TestCase):
    def test_item_and_discount(self):
        s=snapshot([{"response":{"header":{"resultCode":"00"},"body":{"items":{"item":[{"cltrMngNo":"2026-001","pbctCdtnNo":"123","apslEvlAmt":"1000000","lowstBidPrcIndctCont":"800000"}]}}}}],T)
        self.assertEqual(s["lots"][0]["appraisal_discount_pct"],20.0)
        self.assertEqual(s["lots"][0]["legal_review"],"NOT_VERIFIED")
    def test_missing_identifier_rejected(self):
        with self.assertRaises(ContractError): normalized({"onbidCltrNm":"test"},T)
    def test_error_code_rejected(self):
        with self.assertRaises(ContractError): snapshot([{"header":{"resultCode":"20"},"body":{}}],T)
    def test_non_numeric_price_rejected(self):
        with self.assertRaises(ContractError): normalized({"cltrMngNo":"X","lowstBidPrcIndctCont":"private"},T)
    def test_duplicate_rejected(self):
        with self.assertRaises(ContractError): snapshot([{"body":{"items":{"item":[{"cltrMngNo":"X"},{"cltrMngNo":"X"}]}}}],T)
    def test_empty_response(self):
        self.assertEqual(snapshot([{"body":{"totalCount":0}}],T)["count"],0)
    def test_fixture_mode_no_credential(self):
        with tempfile.TemporaryDirectory() as d:
            fixture=Path(d)/"fixture.json"
            target=Path(d)/"preview.json"
            fixture.write_text(json.dumps({"body":{"items":{"item":[{"cltrMngNo":"X"}]}}}))
            self.assertEqual(main(["--fixture",str(fixture),"--output",str(target)]),0)
            self.assertEqual(json.loads(target.read_text())["count"],1)
            with self.assertRaises(SystemExit):
                main(["--fixture",str(fixture),"--output",str(target)])
if __name__=="__main__":
    unittest.main()
