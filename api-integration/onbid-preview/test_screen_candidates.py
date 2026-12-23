import unittest
from screen_candidates import triage
class CandidateScreenTests(unittest.TestCase):
    def test_high_discount_is_not_an_automatic_bid(self):
        report=triage({"schema_version":1,"mode":"READ_ONLY_UNVERIFIED","lots":[
          {"id":"onbid:2026-001","appraisal_discount_pct":70.0}]})
        self.assertFalse(report["items"][0]["automatic_bid_enabled"])
        self.assertEqual(report["items"][0]["review_status"],"MANUAL_REVIEW_REQUIRED")
    def test_forged_id_rejected(self):
        with self.assertRaises(ValueError):
            triage({"schema_version":1,"mode":"READ_ONLY_UNVERIFIED","lots":[{"id":"DEMO-001"}]})
    def test_empty_batch_is_not_a_recommendation(self):
        self.assertEqual(triage({"schema_version":1,"mode":"READ_ONLY_UNVERIFIED","lots":[]})["investment_recommendations"],0)
