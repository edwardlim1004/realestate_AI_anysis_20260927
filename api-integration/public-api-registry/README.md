# 공공데이터 API 등록 목록과 BossAuction 수집

개발계정 승인 항목 10종과 실제 호출 확인 상태를 관리합니다. 금회 연동은 온비드 부동산 목록, 국토부 아파트 상세 매매, 연립·다세대 매매입니다.

## Files
- `approved_services.json`: names, approval and expiry dates; known catalog service base URLs where directly verified.
- `validate_registry.py`: offline schema, dates, duplicate and credential-inclusion validator.
- `test_registry.py`: five deterministic unit tests.

## Run offline
```bash
python api-integration/public-api-registry/validate_registry.py
python -m unittest discover -s api-integration/public-api-registry -p 'test_registry.py' -v
```

## Before connecting production
1. For each exact approved service on data.go.kr, download the official utilization guide and verify request operation, mandatory parameters, data format, pagination and per-day quota. Distinguish old vs next-generation Onbid services; unconfirmed operations remain `VERIFY_GUIDE`.
2. Store credentials **only** in GitHub Settings → Secrets and variables → Actions. Check whether existing `MOLIT_SERVICE_KEY` covers the approved services; use independent `ONBID_SERVICE_KEY` where necessary. Never put values in PR, issues, scripts, browser JavaScript, or logs.
3. Use an isolated, manually approved read-only smoke request with tiny page size; record only HTTP status, response shape, row count and capture time, without printing the key or personal records.
4. Implement incremental collector separately; audit duplicates, scope, checksum, missing pages and response errors before linking to `bossauction-lab/`. Do not modify main, Pages, existing R2/Drive data, or place bids without explicit approval.

Catalog verification:
- https://www.data.go.kr/data/15126370/openapi.do (state property service base URL)
- https://www.data.go.kr/data/15134735/openapi.do (BuildingHUB service base URL)

목록의 URL은 서비스 기본 주소입니다. 실제 작업 주소와 응답 처리는 `public_api.py`에서 관리합니다.

## Actions 실행 결과

- `api-status.json`에 서비스별 조회 상태, 표본 수와 필드명을 기록합니다.
- `onbid-lots.json`에 서울 4개 구의 공식 수집 상태와 공개 필드, 국토부 실거래 집계를 저장합니다.
- `bossauction-review.html`은 실행 결과를 담은 단일 HTML입니다. 아티팩트 ZIP을 풀고 파일을 열면 브라우저에서 확인할 수 있습니다.
- PR #50의 같은 저장소 브랜치 업데이트와 수동 실행을 지원합니다. 결과는 Actions 다운로드 항목으로 제공됩니다.
