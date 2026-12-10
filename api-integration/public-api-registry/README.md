# Approved public APIs — registration preparation (2026-12-10)

Ten development-account approvals are inventoried without API keys or personal information. This is **not** proof of successful API connectivity or live auction data.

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

Both listed URLs are service bases **not confirmed operations**. Eight other precise endpoints are deliberately unfilled pending guide review.
