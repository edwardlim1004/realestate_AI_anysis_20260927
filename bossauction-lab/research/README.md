# EdwardAuction: evidence-gated valuation and history research v0.1

**No real property selection or verified investment return is claimed.** This draft contains an offline analytical engine and tests only. It is not a bidder, order executor, legal opinion, or operational auction collector. `main`, Pages, R2, Drive and Secrets are unchanged.

## Research pipeline
1. Start with a provenance-verified Onbid lot from the separate Draft PR #51, never a demo fixture or unverified scrape.
2. Join to MOLIT official sale transactions by official parcel/building identifier and subject similarity; **do not silently geocode or match addresses**. The prototype accepts only manually verified comparables in the same property type/market area — the caller is responsible for those checks.
3. Require 5+ verified comparable sales in the prior 18 months, floor-area difference <=20%; trim extreme relative prices by transparent +/-35% median rule. Record transaction IDs, as-of date and price dispersion.
4. Report historical median, conservative 25th–75th percentile band, and research-only ceiling **only after** registry, tenancy, possession, encumbrances, tax, current sale notice, building-register and all-cost review fields are verified.
5. Historical percentile is calculated **only within the same source / property category / geography / metric, 24+ observations**. Never combine Court auction data with Onbid statistics or average ratios into a housing price index.
6. No AI-generated legal clearance, guaranteed forecast, actionable bid, auto auction submission, transaction or investment recommendation.

## Sources to ingest (not yet ingested)
- KAMCO Onbid annual regional auction statistics **2013–2025**: https://www.data.go.kr/data/15054749/fileData.do
- KAMCO Onbid monthly regional statistics **2024-01–2026-11**: https://www.data.go.kr/data/15140290/fileData.do
- Onbid official bidding statistics: https://www.onbid.co.kr/op/guid/guidpage/GuidPageController/mvmnBidStats.do
- Court auction monthly trend (third-party, do not compare directly to Onbid): https://auct.kr/stats/report
- MOLIT transaction APIs and BuildingHUB: see separate approved API inventory Draft PR #50.

## Validation and next work
```bash
cd bossauction-lab/research
python -m unittest -v
```
- Unit tests are deterministic and use fictional data.
- Remaining work: audited official CSV ingestion; temporal backtest by vintage and region/category, same-parcel transaction matching, valuation uncertainty intervals, tax/loan stress tests and usability of report in Classic/Advanced UI.
- Safety: prior agreed loss limit 15% of overall assets; no leverage, no unauthorized execution; initial paper-auction sample before any actual bid.
