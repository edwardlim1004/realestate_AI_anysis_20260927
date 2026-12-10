"""Run representative read-only calls and write status without response values."""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from public_api import APARTMENT, ONBID, VILLA, ApiError, fetch_page

KST = timezone(timedelta(hours=9))


def run_probes(now, request=fetch_page):
    month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y%m")
    onbid = {"prptDivCd": "0007,0010,0005,0002,0003,0006,0008,0011,0013",
             "pvctTrgtYn": "N", "dspsMthodCd": "0001", "resultType": "json"}
    trade = {"LAWD_CD": "11710", "DEAL_YMD": month}
    checks = {}
    for name, endpoint, secret, params in (
        ("onbid_list", ONBID, "ONBID_SERVICE_KEY", onbid),
        ("molit_apartment_sale", APARTMENT, "MOLIT_SERVICE_KEY", trade),
        ("molit_villa_sale", VILLA, "MOLIT_SERVICE_KEY", trade),
    ):
        try:
            total, rows = request(endpoint, os.getenv(secret), {**params, "pageNo": 1, "numOfRows": 2})
            if total > 0 and not rows:
                raise ApiError("EMPTY_PAGE_WITH_POSITIVE_TOTAL")
            checks[name] = {"status": "ok", "total": total, "sample_count": len(rows),
                            "field_names": sorted(rows[0]) if rows else []}
        except ApiError as error:
            checks[name] = {"status": "error", "reason": error.code}
    return checks


if __name__ == "__main__":
    now = datetime.now(KST)
    results = run_probes(now)
    output = Path(os.environ.get("AUCTION_ARTIFACT_DIR", "auction-artifact"))
    output.mkdir(parents=True, exist_ok=True)
    (output / "api-status.json").write_text(
        json.dumps({"checkedAt": now.isoformat(), "apis": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    lines = ["### 공공데이터 API 조회 확인", "", "| API | 상태 | 응답 표본 수 |", "| --- | --- | ---: |"]
    for api, status in results.items():
        lines.append(f"| {api} | {status.get('reason', status['status'])} | {status.get('sample_count', '—')} |")
    summary = "\n".join(lines) + "\n"
    print(summary)
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as file:
            file.write(summary)
    raise SystemExit(0 if all(check["status"] == "ok" for check in results.values()) else 1)
