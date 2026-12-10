const SCOPES = ["중랑구", "송파구", "서초구", "강동구"];
const FORMAT = "bossauction-official-v1";
const STATUS = new Set(["ok", "partial", "error"]);
const NOTICE_AGE_MS = 36 * 60 * 60 * 1000;
const FLAG_NAMES = new Set([
  "지분 매각", "일괄입찰", "공고 정정 이력", "지분 매각 여부 원문 확인", "최저입찰가 총액 여부 원문 확인",
]);

function integer(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

function timestamp(value) {
  return typeof value === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?\+09:00$/.test(value)
    ? Date.parse(value) : NaN;
}

export function officialSnapshot(text, now) {
  if (!text.trimStart().startsWith("{")) return null;
  let raw;
  try { raw = JSON.parse(text); } catch { return null; }
  if (raw?.format !== FORMAT) return null;
  const collectedAt = timestamp(raw.collectedAt);
  if (!Number.isFinite(collectedAt) || collectedAt > now.getTime() + 5 * 60 * 1000
      || !STATUS.has(raw.collectionStatus) || !Array.isArray(raw.lots)
      || (raw.collectionStatus === "error" && raw.lots.length > 0)) {
    throw new Error("온비드 수집본의 시각 또는 수집 상태가 올바르지 않습니다.");
  }
  const scopes = SCOPES.map(district => {
    const row = raw.scope?.[district];
    if (!row || !STATUS.has(row.status)
        || (row.status !== "error" && (!integer(row.received) || !integer(row.matched) || row.matched > row.received))) {
      throw new Error("온비드 수집본의 지역별 집계가 올바르지 않습니다.");
    }
    const reason = typeof row.reason === "string" && /^[A-Z0-9_]{1,60}$/.test(row.reason) ? row.reason : null;
    const categories = Object.entries(row.categories ?? {}).filter(([name, count]) =>
      /^[가-힣A-Za-z0-9()/·-]{1,34}$/.test(name) && integer(count));
    return { district, status: row.status, received: row.received, matched: row.matched, reason, categories };
  });
  if (scopes.reduce((sum, row) => sum + (row.matched || 0), 0) !== raw.lots.length
      || (raw.collectionStatus === "ok" && scopes.some(scope => scope.status !== "ok"))
      || (raw.collectionStatus === "error" && scopes.some(scope => scope.status !== "error"))) {
    throw new Error("온비드 수집본의 물건 수와 지역별 집계가 일치하지 않습니다.");
  }
  const marketQueries = Object.values(raw.market?.queries ?? {}).flatMap(months => Object.values(months ?? {}));
  const marketSummary = Array.isArray(raw.market?.summary) ? raw.market.summary.filter(row =>
    SCOPES.includes(row?.district) && ["아파트", "빌라"].includes(row.kind)
    && integer(row.sampleCount) && integer(row.monthsComplete) && row.monthsComplete <= 3).slice(0, 8) : [];
  const lots = raw.lots.map(lot => {
    if (!lot || typeof lot !== "object" || !/^[-0-9A-Za-z]{1,45}$/.test(lot.sourcePropertyId ?? "")
        || !/^\d{1,20}$/.test(lot.sourceTermId ?? "") || lot.id !== `ONBID-${lot.sourcePropertyId}-${lot.sourceTermId}`
        || !SCOPES.includes(lot.district) || lot.channel !== "public"
        || !Number.isFinite(timestamp(lot.bidStartAt)) || !Number.isFinite(timestamp(lot.bidEndAt))
        || timestamp(lot.bidStartAt) >= timestamp(lot.bidEndAt) || lot.date !== lot.bidEndAt.slice(0, 10)) {
      throw new Error("온비드 수집본의 물건 식별자 또는 입찰 일정이 올바르지 않습니다.");
    }
    return lot;
  });
  return {
    collectedAt: raw.collectedAt, status: raw.collectionStatus, scopes, lots,
    stale: now.getTime() - collectedAt > NOTICE_AGE_MS,
    marketSuccess: marketQueries.filter(row => row?.status === "ok").length, marketTotal: marketQueries.length, marketSummary,
  };
}

export function officialLot(raw, now, stale) {
  const market = raw.market;
  const bands = Array.isArray(market?.bands) ? market.bands.filter(band => band
    && [band.areaFrom, band.sampleCount, band.medianPrice, band.minPrice, band.maxPrice].every(integer)
    && (band.areaTo === null || (integer(band.areaTo) && band.areaTo > band.areaFrom))
    && band.sampleCount >= 3 && band.minPrice <= band.medianPrice && band.medianPrice <= band.maxPrice
    && typeof band.lastContract === "string" && /^\d{4}-\d\d-\d\d$/.test(band.lastContract)).slice(0, 4) : [];
  const official = {
    stale, expired: now.getTime() >= timestamp(raw.bidEndAt),
    propertyId: raw.sourcePropertyId, termId: raw.sourceTermId,
    startsAt: raw.bidStartAt, endsAt: raw.bidEndAt,
    modifiedAt: Number.isFinite(timestamp(raw.sourceModifiedAt)) ? raw.sourceModifiedAt : null,
    flags: Array.isArray(raw.flags) ? raw.flags.filter(flag => FLAG_NAMES.has(flag)) : [],
    buildingArea: Number.isFinite(raw.reportedBuildingArea) && raw.reportedBuildingArea > 0 ? raw.reportedBuildingArea : null,
    marketStatus: market?.status === "ok" ? "ok" : "partial",
    marketPeriod: [market?.periodStart, market?.periodEnd].every(value => typeof value === "string" && /^\d{6}$/.test(value))
      ? `${market.periodStart}~${market.periodEnd}` : null,
    bands,
  };
  const active = now.getTime() >= timestamp(raw.bidStartAt) && !official.expired;
  return { official, sourceStatus: official.expired ? "입찰 마감" : active ? "입찰 중" : "입찰 예정" };
}
