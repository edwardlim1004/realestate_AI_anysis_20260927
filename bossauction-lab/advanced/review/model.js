import { dateOK, parseImport } from "../core.js";
import { officialLot, officialSnapshot } from "./official.js";

const DISTRICTS = ["중랑구", "송파구", "서초구", "강동구"];
const PROPERTY_TYPES = new Map([
  ["아파트", "아파트"], ["공동주택(아파트)", "아파트"],
  ["빌라", "빌라"], ["다세대", "빌라"], ["다세대주택", "빌라"], ["연립", "빌라"], ["연립주택", "빌라"],
]);
const SONGPA_PRIORITY = /(?:^|[\s,])(?:방이동|오금동|잠실(?:본|[2-7])?동)(?=$|[\s,])/;
const CLOSED = new Set(["취소", "취하", "유찰", "낙찰", "매각", "매각완료", "종료", "변경", "연기", "중지", "0010", "0011", "0012"]);
const ACTIVE = new Set(["진행", "진행중", "진행예정", "입찰중", "입찰예정", "매각예정", "공고중", "신건"]);
export const POLICY = Object.freeze({ totalCapital: 100_000_000, perLotLimit: 30_000_000, perLotRate: 0.30, appraisalLimit: 300_000_000 });

export function kstDate(now = new Date()) {
  const parts = new Intl.DateTimeFormat("ko-KR", {
    timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(now);
  return ["year", "month", "day"].map(type => parts.find(part => part.type === type).value).join("-");
}

function districtOf(lot) {
  const seoul = /^서울(?:특별시|시)?(?:[\s,]|$)/;
  if (!seoul.test(lot.location) && !seoul.test(lot.region)) return null;
  if (!seoul.test(lot.location) && /^(?:경기도|인천|부산|대구|광주|대전|울산|세종|강원|충청|전라|경상|제주)/.test(lot.location)) return null;
  const address = [lot.region, lot.location].join(" ");
  const matches = DISTRICTS.filter(district => new RegExp(`(?:^|[\\s,])${district}(?=$|[\\s,])`).test(address));
  return matches.length === 1 ? matches[0] : null;
}

function screen(lot, asOf) {
  const district = districtOf(lot);
  const type = PROPERTY_TYPES.get(lot.type.replace(/\s/g, ""));
  const status = lot.sourceStatus?.replace(/\s/g, "");
  if (CLOSED.has(status) || (lot.date && lot.date < asOf)) return { reason: "종료·변경 또는 기일 경과" };
  if (!district || !type || lot.appraisal > POLICY.appraisalLimit) return { reason: "관심 조건 밖" };
  if (!(lot.appraisal > 0) || !Number.isSafeInteger(lot.appraisal)) return { reason: "감정가 미확인" };
  const priority = (district === "송파구" && SONGPA_PRIORITY.test(lot.location) ? 2 : 0)
    + (type === "빌라" && lot.appraisal >= 100_000_000 && lot.appraisal < 200_000_000 ? 1 : 0);
  return { district, type, priority, active: ACTIVE.has(status) };
}

export function reviewImport(source, filename, { now = new Date(), asOf = kstDate(now), demo = false } = {}) {
  if (!dateOK(asOf)) throw new Error("검토 기준일이 올바르지 않습니다.");
  const snapshot = officialSnapshot(source, now);
  if (snapshot && !snapshot.lots.length) {
    return { candidates: [], excluded: {}, asOf, meta: { count: 0, name: "온비드 수집본", asOf: snapshot.collectedAt, official: snapshot } };
  }
  const { lots, meta } = parseImport(source, filename);
  if (snapshot) {
    meta.name = "온비드 수집본";
    meta.official = snapshot;
  }
  const candidates = [];
  const excluded = {};
  for (const [index, lot] of lots.entries()) {
    const evidence = snapshot ? officialLot(snapshot.lots[index], now, snapshot.stale) : null;
    const result = evidence?.official.expired ? { reason: "입찰 마감" } : screen(lot, asOf);
    if (result.reason) {
      excluded[result.reason] = (excluded[result.reason] ?? 0) + 1;
    } else {
      candidates.push({ ...lot, ...result, ...evidence, demo: demo || /^(?:DEMO|SAMPLE|TEST)-/i.test(lot.id) });
    }
  }
  candidates.sort((a, b) => b.priority - a.priority
    || (a.date || "9999").localeCompare(b.date || "9999") || a.id.localeCompare(b.id));
  return { candidates, excluded, meta, asOf };
}

export function calculateFunding({ capital, bid, acquisition, repairs, assumedLiabilities, reserve, confirmedLoan }) {
  const amounts = [capital, bid, acquisition, repairs, assumedLiabilities, reserve, confirmedLoan];
  if (amounts.some(value => !Number.isSafeInteger(value) || value < 0)
      || capital <= 0 || capital > POLICY.totalCapital || bid <= 0 || confirmedLoan > bid) {
    throw new Error("원 단위 금액을 모두 확인하세요. 가용자금은 1억 원 이하, 확인된 대출은 입력 입찰가 이하여야 합니다.");
  }
  const gross = bid + acquisition + repairs + assumedLiabilities + reserve;
  if (!Number.isSafeInteger(gross)) throw new Error("비용 합계가 계산 범위를 초과했습니다.");
  const cash = gross - confirmedLoan;
  const limit = Math.min(POLICY.perLotLimit, Math.floor(capital * POLICY.perLotRate));
  return { gross, cash, limit, excess: Math.max(0, cash - limit), within: cash <= limit };
}

export function decision(lot, funding, checks) {
  const reasons = [];
  if ((!lot.sourceUrl && !lot.official) || !checks.source) reasons.push("원문 식별자와 원문 상태 확인");
  if (lot.official?.stale) reasons.push("수집 36시간 경과. 최신 자료 다시 확인");
  if (lot.official?.expired) reasons.push("입찰 마감");
  if (lot.official?.flags.length && !checks.rights) reasons.push(...lot.official.flags);
  if (!lot.active || !lot.date) reasons.push("입찰 가능 상태와 기일 확인");
  if (!Number.isSafeInteger(lot.minimum) || lot.minimum <= 0 || !checks.price) reasons.push("최저가와 입찰 조건 확인");
  if (!checks.rights) reasons.push("권리·인수 부담 직접 확인");
  if (!funding || !checks.funding) reasons.push("비용과 조달액 확인");
  if (funding?.belowMinimum) reasons.push("입력 입찰가가 최저가 미만");
  const result = funding && !funding.within ? "자기자금 한도 초과" : reasons.length ? "검토 보류" : "모의 검토 통과";
  return { result, reasons };
}
