import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ops_health import assess


class OpsHealthTests(unittest.TestCase):
    def setUp(self):
        self.status = {
            "as_of_kst": "2026-11-20",
            "total_completed_scopes": 51256,
            "total_scopes": 51256,
            "last_run_failures": 0,
            "last_run_requests": 20,
            "last_run_success": 20,
        }
        self.quality = {"status": "REVIEW", "structuralErrors": [], "qualityWarnings": [], "checkedAtKST": "2026-11-20T08:00:00+09:00"}
        self.today = date(2026, 11, 20)

    def test_storage_scope_count_not_semantic_validation(self):
        report = assess(self.status, self.quality, [], self.today)
        self.assertIn("manifest progress only", report["storage_scope_progress"]["meaning"])
        self.assertEqual(report["status"], "REVIEW")

    def test_latest_workflow_failure_requires_action(self):
        runs = [{
            "name": "Seoul Gyeonggi and Daejeon Apartment Collector (Safe)",
            "status": "completed",
            "conclusion": "failure",
            "id": 12,
            "created_at": "2026-11-19T22:00:00Z",
            "html_url": "https://github.com/example/repo/actions/runs/12",
        }]
        report = assess(self.status, self.quality, runs, self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")
        self.assertTrue(any("Latest run failed" in issue for issue in report["incidents"]))

    def test_stale_status_is_not_pass(self):
        self.status["as_of_kst"] = "2026-11-16"
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")

    def test_structural_errors_block(self):
        self.quality["structuralErrors"] = ["unexpected null region"]
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")

    def test_no_failure_when_latest_recovered(self):
        runs = [
            {
                "name": "Build Metro Monthly History",
                "status": "completed",
                "conclusion": "failure",
                "created_at": "2026-11-19T20:00:00Z",
            },
            {
                "name": "Build Metro Monthly History",
                "status": "completed",
                "conclusion": "success",
                "created_at": "2026-11-19T22:00:00Z",
            },
        ]
        report = assess(self.status, self.quality, runs, self.today)
        self.assertFalse(any("Latest run failed" in issue for issue in report["incidents"]))

    def test_boolean_scope_counts_are_invalid(self):
        self.status["total_completed_scopes"] = True
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")
        self.assertIn("Collector scope totals missing/invalid", report["incidents"])

    def test_negative_scope_count_is_invalid(self):
        self.status["total_completed_scopes"] = -1
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")
        self.assertIn("Collector scope totals missing/invalid", report["incidents"])

    def test_malformed_run_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            assess(self.status, self.quality, [{"created_at": None}], self.today)

    def test_no_activity_cannot_be_interpreted_as_recovery(self):
        self.status.update(last_run_requests=0, last_run_success=0)
        self.quality["checkedAtKST"] = "2026-11-20T08:00:00+09:00"
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "REVIEW")
        self.assertTrue(any("NO_ACTIVITY" in x for x in report["warnings"]))

    def test_stale_quality_report_requires_action(self):
        self.status.update(last_run_requests=20, last_run_success=20)
        self.quality["checkedAtKST"] = "2026-11-16T08:00:00+09:00"
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")
        self.assertTrue(any("quality report is stale" in x for x in report["incidents"]))

    def test_inconsistent_collector_counters_require_action(self):
        self.status.update(last_run_requests=2, last_run_success=3)
        self.quality["checkedAtKST"] = "2026-11-20T08:00:00+09:00"
        report = assess(self.status, self.quality, [], self.today)
        self.assertIn("Collector execution counters are inconsistent", report["incidents"])

    def test_missing_quality_timestamp_blocks_pass(self):
        self.status.update(last_run_requests=20, last_run_success=20)
        self.quality.pop("checkedAtKST")
        report = assess(self.status, self.quality, [], self.today)
        self.assertEqual(report["status"], "ACTION_REQUIRED")

    def test_report_identifies_pinned_main_commit(self):
        report = assess(
            self.status, self.quality, [], self.today,
            source_commit="a" * 40,
        )
        self.assertEqual(report["evidence_source"]["branch"], "main")
        self.assertEqual(report["evidence_source"]["commit"], "a" * 40)


if __name__ == "__main__":
    unittest.main()
