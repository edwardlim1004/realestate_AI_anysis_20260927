"""Build a public-field-only BossAuction snapshot and a collection briefing."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
from statistics import median

from probe_api import KST
from public_api import APARTMENT, ONBID, VILLA, ApiError, fetch_page

DISTRICTS = {"중랑구": "11260", "송파구": "11710", "서초구": "11650", "강동구": "11740"}
ONBID_FILTER = {"prptDivCd": "0007,0010,0005,0002,0003,0006,0008,0011,0013",
                "pvctTrgtYn": "N", "dspsMthodCd": "0001", "resultType": "json",
                "lctnSdnm": "서울특별시", "apslEvlAmtEnd": "300000000"}
ONBID_CATALOG = "https://www.data.go.kr/data/15157207/openapi.do"
ONBID_SITE = "https://www.onbid.co.kr/"
VILLA_NAMES = {"다세대주택", "다세대", "연립주택", "연립", "연립다세대", "연립/다세대", "연립및다세대", "다세대및연립", "다세대/연립", "빌라"}
TRADE_SOURCES = {"아파트": APARTMENT, "빌라": VILLA}
AREAS = [(0, 40), (40, 60), (60, 85), (85, None)]


def pages(request, endpoint, key, parameters, *, size=100, max_pages=8):
    expected = None
    seen = []
    for page in range(1, max_pages + 1):
        total, rows = request(endpoint, key, {**parameters, "pageNo": page, "numOfRows": size})
        if expected is not None and expected != total:
            raise ApiError("COUNT_CHANGED_DURING_PAGINATION")
        expected = total
        if total == 0:
            return []
        if not rows or len(rows) > size or len(seen) + len(rows) > total:
            raise ApiError("INCOMPLETE_PAGINATION")
        seen.extend(rows)
        if len(seen) == total:
            return seen
    raise ApiError("PAGE_LIMIT")


def plain(value):
    return str(value if value is not None else "").strip()


def money(value):
    text = plain(value)
    if not re.fullmatch(r"(?:\d{1,12}|\d{1,3}(?:,\d{3}){1,3})", text):
        return None
    return int(text.replace(",", ""))


def clean_area(value):
    if not re.fullmatch(r"\d{1,5}(?:\.\d{1,12})?", plain(value)):
        return None
    value = float(value)
    return value if value > 0 else None


def api_timestamp(value):
    value = plain(value)
    if not re.fullmatch(r"\d{12}|\d{14}", value):
        return None
    try:
        return datetime.strptime(value, "%Y%m%d%H%M" if len(value) == 12 else "%Y%m%d%H%M%S").replace(tzinfo=KST)
    except ValueError:
        return None


def normalize_lot(row, district, now):
    if plain(row.get("lctnSdnm")) not in {"서울", "서울시", "서울특별시"} or plain(row.get("lctnSggnm")) != district:
        return "지역 불일치·미확인", None
    use = re.sub(r"\s", "", plain(row.get("cltrUsgSclsCtgrNm")))
    if use == "아파트":
        property_type = "아파트"
    elif use in VILLA_NAMES:
        property_type = "빌라"
    else:
        return "관심 주택유형 외·미확인", None
    if plain(row.get("dspsMthodCd")).zfill(4) != "0001":
        return "매각 여부 미확인", None
    appraisal = money(row.get("apslEvlAmt"))
    if not appraisal or appraisal > 300_000_000:
        return "감정가 범위 밖·미확인", None
    property_id = plain(row.get("cltrMngNo"))
    term_id = plain(row.get("pbctCdtnNo"))
    if not re.fullmatch(r"[0-9A-Za-z-]{1,45}", property_id) or not re.fullmatch(r"\d{1,20}", term_id):
        return "공식 물건·조건 식별자 누락", None
    state = plain(row.get("pbctStatCd")).zfill(4)
    starts, ends = (api_timestamp(row.get(key)) for key in ("cltrBidBgngDt", "cltrBidEndDt"))
    if state not in {"0001", "0002"} or not starts or not ends or not starts < ends or now >= ends:
        return "입찰기간 종료·상태 미확인", None
    dong = plain(row.get("lctnEmdNm"))
    if not re.fullmatch(r"[가-힣0-9]{1,22}(?:동|가|리)", dong):
        dong = ""
    area = clean_area(row.get("bldSqms"))
    unit_type = plain(row.get("totalamtUnpcDivCd")).zfill(4)
    minimum = money(row.get("lowstBidPrcIndctCont")) if unit_type == "0001" else None
    flags = []
    for field, label in (
        ("alcYn", "지분 매각"), ("batcBidYn", "일괄입찰"), ("crtnYn", "공고 정정 이력"),
    ):
        if plain(row.get(field)) == "Y":
            flags.append(label)
    if plain(row.get("alcYn")) not in {"Y", "N"}:
        flags.append("지분 매각 여부 원문 확인")
    if unit_type != "0001":
        flags.append("최저입찰가 총액 여부 원문 확인")
    updated = api_timestamp(row.get("mdfcnDt"))
    location = " ".join(filter(None, ("서울특별시", district, dong)))
    return None, {
        "id": f"ONBID-{property_id}-{term_id}",
        "channel": "public",
        "title": f"{dong or district} {property_type} 공매 · {property_id}",
        "region": "서울특별시", "type": property_type, "location": location,
        "authority": "한국자산관리공사 온비드", "appraisal": appraisal, "minimum": minimum or None,
        "date": ends.date().isoformat(), "sourceStatus": "입찰예정" if now < starts else "입찰중",
        "bidStartAt": starts.isoformat(), "bidEndAt": ends.isoformat(),
        "sourceModifiedAt": updated.isoformat() if updated else None,
        "sourcePropertyId": property_id, "sourceTermId": term_id, "flags": flags,
        "reportedBuildingArea": area, "district": district, "dong": dong,
    }


def collect_lots(now, key, request):
    scope, unique, exclusions = {}, {}, Counter()
    for district in DISTRICTS:
        try:
            rows = pages(request, ONBID, key, {**ONBID_FILTER, "lctnSggnm": district})
        except ApiError as error:
            scope[district] = {"status": "error", "reason": error.code}
            continue
        matching_types = Counter()
        matched = 0
        district_lots = {}
        conflicts = set()
        for row in rows:
            category = re.sub(r"\s+", "", plain(row.get("cltrUsgSclsCtgrNm")))
            if not re.fullmatch(r"[가-힣A-Za-z0-9()/·-]{1,34}", category):
                category = "미확인"
            matching_types[category] += 1
            reason, lot = normalize_lot(row, district, now)
            if reason:
                exclusions[reason] += 1
                continue
            key_id = lot["id"]
            if key_id in district_lots:
                if district_lots[key_id] != lot:
                    conflicts.add(key_id)
                else:
                    exclusions["동일 물건·조건 중복"] += 1
            else:
                district_lots[key_id] = lot
        for key_id, lot in district_lots.items():
            if key_id not in conflicts:
                unique[key_id] = lot
                matched += 1
        if conflicts:
            exclusions["상충하는 물건·조건"] += len(conflicts)
        scope[district] = {"status": "partial" if conflicts else "ok", "received": len(rows), "matched": matched,
                           "categories": dict(sorted(matching_types.items()))}
    if all(value["status"] == "ok" for value in scope.values()):
        status = "ok"
    elif all(value["status"] == "error" for value in scope.values()):
        status = "error"
    else:
        status = "partial"
    return status, scope, sorted(unique.values(), key=lambda row: (row["bidEndAt"], row["id"])), dict(exclusions)


def complete_months(now):
    cursor = now.date().replace(day=1)
    months = []
    for _ in range(3):
        cursor = (cursor - timedelta(days=1)).replace(day=1)
        months.append(cursor.strftime("%Y%m"))
    return sorted(months)


def normalize_trade(row, month):
    cancellation = plain(row.get("cdealType")).upper()
    cancelled_at = plain(row.get("cdealDay"))
    if cancellation not in {"", "N", "0", "-"} or cancelled_at not in {"", "-", "0"}:
        return None
    dong = plain(row.get("umdNm"))
    area = clean_area(row.get("excluUseAr"))
    price = money(row.get("dealAmount"))
    try:
        contracted = date(int(row.get("dealYear")), int(row.get("dealMonth")), int(row.get("dealDay")))
    except (TypeError, ValueError):
        return None
    if not (dong and area and price and contracted.strftime("%Y%m") == month):
        return None
    return dong, area, price * 10_000, contracted.isoformat()


def compare_market(now, key, request, lots):
    months = complete_months(now)
    scope, grouped, summary = {}, {}, []
    for district, code in DISTRICTS.items():
        for kind, endpoint in TRADE_SOURCES.items():
            bucket = {}
            clean = []
            for month in months:
                try:
                    rows = pages(request, endpoint, key, {"LAWD_CD": code, "DEAL_YMD": month})
                    normalized = [trade for row in rows if (trade := normalize_trade(row, month))]
                    clean.extend(normalized)
                    bucket[month] = {"status": "ok", "received": len(rows), "usable": len(normalized)}
                except ApiError as error:
                    bucket[month] = {"status": "error", "reason": error.code}
            scope[f"{district} {kind}"] = bucket
            by_dong = defaultdict(list)
            for trade in clean:
                by_dong[trade[0]].append(trade)
            complete = all(result["status"] == "ok" for result in bucket.values())
            grouped[district, kind] = (by_dong, complete)
            summary.append({"district": district, "kind": kind, "sampleCount": len(clean),
                            "monthsComplete": sum(result["status"] == "ok" for result in bucket.values())})
    for lot in lots:
        trades, complete = grouped[lot["district"], lot["type"]]
        current = trades.get(lot["dong"], [])
        market = {"status": "ok" if complete else "partial", "sampleCount": len(current),
                  "periodStart": months[0], "periodEnd": months[-1], "bands": []}
        for lo, hi in AREAS:
            group = [trade for trade in current if trade[1] >= lo and (hi is None or trade[1] < hi)]
            if len(group) >= 3:
                prices = [trade[2] for trade in group]
                market["bands"].append({
                    "areaFrom": lo, "areaTo": hi, "sampleCount": len(group),
                    "medianPrice": int(median(prices)), "minPrice": min(prices), "maxPrice": max(prices),
                    "lastContract": max(trade[3] for trade in group),
                })
        lot["market"] = market
    return {"months": months, "queries": scope, "summary": summary}


def make_snapshot(now, onbid_key, molit_key, request=fetch_page):
    status, onbid, lots, exclusions = collect_lots(now, onbid_key, request)
    market = compare_market(now, molit_key, request, lots)
    return {
        "format": "bossauction-official-v1", "sourceName": "한국자산관리공사 온비드",
        "collectedAt": now.isoformat(), "collectionStatus": status,
        "sourceCatalog": ONBID_CATALOG, "sourceSite": ONBID_SITE,
        "scope": onbid, "exclusions": exclusions, "market": market, "lots": lots,
    }


def write_results(snapshot, output):
    output.mkdir(parents=True, exist_ok=True)
    (output / "onbid-lots.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    market = [item for query in snapshot["market"]["queries"].values() for item in query.values()]
    lines = [
        "### BossAuction 공식 데이터 브리핑", "",
        f"- 수집 시각 {snapshot['collectedAt']}",
        f"- 온비드 {snapshot['collectionStatus']} · 후보 {len(snapshot['lots'])}건",
        f"- 실거래 조회 완료 {sum(item['status'] == 'ok' for item in market)}/{len(market)}건", "",
        "| 지역 | 조회 상태 | API 수신 | 조건 일치 |", "| --- | --- | ---: | ---: |",
    ]
    for district, result in snapshot["scope"].items():
        lines.append(f"| {district} | {result.get('reason', result['status'])} | {result.get('received', '—')} | {result.get('matched', '—')} |")
    categories = Counter()
    for scope in snapshot["scope"].values():
        categories.update(scope.get("categories", {}))
    if categories:
        lines.extend(["", "온비드 응답의 용도 분포"])
        lines.extend(f"- {category} {count}건" for category, count in categories.most_common())
    if snapshot["exclusions"]:
        lines.extend(["", "선별 제외 사유"])
        lines.extend(f"- {reason} {count}건" for reason, count in sorted(snapshot["exclusions"].items()))
    briefing = "\n".join(lines) + "\n"
    (output / "briefing.md").write_text(briefing, encoding="utf-8")
    print(briefing)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as file:
            file.write(briefing)
    return snapshot["collectionStatus"] == "ok" and all(row["status"] == "ok" for row in market)


if __name__ == "__main__":
    snapshot = make_snapshot(datetime.now(KST), os.getenv("ONBID_SERVICE_KEY"), os.getenv("MOLIT_SERVICE_KEY"))
    raise SystemExit(0 if write_results(snapshot, Path(os.getenv("AUCTION_ARTIFACT_DIR", "auction-artifact"))) else 1)
