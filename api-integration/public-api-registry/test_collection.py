import json
import unittest
from datetime import datetime

from collect_auction import complete_months, make_snapshot, normalize_lot, normalize_trade, pages
from probe_api import KST
from public_api import ONBID, ApiError, parse_page

NOW = datetime(2026, 12, 10, 22, 0, tzinfo=KST)
ONBID_ROW = {
    "cltrMngNo": "TEST-001", "pbctCdtnNo": "1234", "lctnSdnm": "서울특별시",
    "lctnSggnm": "송파구", "lctnEmdNm": "오금동", "cltrUsgSclsCtgrNm": "다세대",
    "dspsMthodCd": "0001", "apslEvlAmt": "150,000,000", "totalamtUnpcDivCd": "0001",
    "lowstBidPrcIndctCont": "85,000,000", "pbctStatCd": "0002", "alcYn": "N",
    "cltrBidBgngDt": 202612101200, "cltrBidEndDt": 202612111700, "bldSqms": "80.24",
}


class PublicApiTests(unittest.TestCase):
    def test_onbid_direct_json_and_molit_xml(self):
        direct = {"header": {"resultCode": "00"}, "body": {"totalCount": "1", "items": {"item": ONBID_ROW}}}
        self.assertEqual(parse_page(json.dumps(direct).encode()), (1, [ONBID_ROW]))
        xml = b"<response><header><resultCode>000</resultCode></header><body><totalCount>0</totalCount><items/></body></response>"
        self.assertEqual(parse_page(xml), (0, []))

    def test_provider_failure_is_not_empty_result(self):
        error = b"<OpenAPI_ServiceResponse><cmmMsgHeader><returnReasonCode>30</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>"
        with self.assertRaisesRegex(ApiError, "PROVIDER_30"):
            parse_page(error)
        with self.assertRaisesRegex(ApiError, "INVALID_TOTAL_COUNT"):
            parse_page(b'{"header":{"resultCode":"00"},"body":{}}')

    def test_pagination_detects_truncation_and_count_change(self):
        with self.assertRaisesRegex(ApiError, "PAGE_LIMIT"):
            pages(lambda *_: (3, [{"id": 1}]), ONBID, "fake", {}, size=1, max_pages=2)
        responses = iter([(2, [{"id": 1}]), (3, [{"id": 2}])])
        with self.assertRaisesRegex(ApiError, "COUNT_CHANGED"):
            pages(lambda *_: next(responses), ONBID, "fake", {}, size=1)


class CollectorTests(unittest.TestCase):
    def test_lot_preserves_dates_and_masks_non_total_price(self):
        _, lot = normalize_lot({**ONBID_ROW, "totalamtUnpcDivCd": "0002", "alcYn": "Y"}, "송파구", NOW)
        self.assertEqual(lot["sourcePropertyId"], "TEST-001")
        self.assertEqual(lot["bidEndAt"], "2026-12-11T17:00:00+09:00")
        self.assertIsNone(lot["minimum"])
        self.assertIn("지분 매각", lot["flags"])
        self.assertIsNone(normalize_lot({**ONBID_ROW, "cltrBidEndDt": 202612102100}, "송파구", NOW)[1])

    def test_complete_months_and_cancelled_trade(self):
        self.assertEqual(complete_months(NOW), ["202609", "202610", "202611"])
        trade = {"dealYear": "2026", "dealMonth": "11", "dealDay": "15", "dealAmount": "12,000",
                 "excluUseAr": "48", "umdNm": "오금동"}
        self.assertEqual(normalize_trade(trade, "202611"), ("오금동", 48.0, 120_000_000, "2026-11-15"))
        self.assertIsNone(normalize_trade({**trade, "cdealType": "O"}, "202611"))

    def test_partial_scope_keeps_valid_comparable_bands(self):
        def sample(endpoint, _key, query):
            if endpoint == ONBID:
                if query["lctnSggnm"] == "강동구":
                    raise ApiError("NETWORK_ERROR")
                return (1, [ONBID_ROW]) if query["lctnSggnm"] == "송파구" else (0, [])
            if query["LAWD_CD"] == "11710" and "RHTrade" in endpoint:
                year, month = query["DEAL_YMD"][:4], query["DEAL_YMD"][4:]
                return (1, [{"dealYear": year, "dealMonth": month, "dealDay": "15", "dealAmount": "12000",
                             "excluUseAr": "48", "umdNm": "오금동"}])
            return (0, [])
        snapshot = make_snapshot(NOW, "fake-1", "fake-2", sample)
        self.assertEqual(snapshot["collectionStatus"], "partial")
        self.assertEqual(snapshot["scope"]["송파구"]["categories"], {"다세대": 1})
        lot, = snapshot["lots"]
        band, = lot["market"]["bands"]
        self.assertEqual(band["sampleCount"], 3)
        self.assertEqual(band["medianPrice"], 120_000_000)


if __name__ == "__main__":
    unittest.main()
