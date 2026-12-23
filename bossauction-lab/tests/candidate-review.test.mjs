import test from "node:test";
import assert from "node:assert/strict";
import { calculateFunding, decision, reviewImport } from "../advanced/review/model.js";

const asOf = "2026-12-06";
const header = "물건ID,구분,물건명,지역,소재지,물건용도,감정가_원,최저가_원,매각기일,물건상태,원문URL";
const sample = "DEMO-SAMPLE,경매,가상 방이동 빌라,서울,서울 송파구 방이동,다세대주택,150000000,90000000,2026-12-08,진행 예정,https://example.org/demo";
const costs = {
  capital: 100_000_000, bid: 90_000_000, acquisition: 3_000_000,
  repairs: 7_000_000, assumedLiabilities: 0, reserve: 2_000_000, confirmedLoan: 70_000_000,
};

test("기존 CSV 반입에서 식별자·기일·원문 상태를 보존하고 우선 후보를 고른다", () => {
  const rows = [
    "DEMO-OTHER,공매,가상 강동 아파트,서울,서울 강동구,아파트,300000000,100000000,2026-12-07,진행 예정,",
    sample,
    "DEMO-CLOSED,공매,가상 취소,서울,서울 강동구,빌라,150000000,90000000,2026-12-08,취소,",
    "DEMO-EXPIRED,경매,가상 기일 경과,서울,서울 강동구,빌라,150000000,90000000,2026-12-05,진행 예정,",
    "DEMO-NOT-SEOUL,경매,가상 범위 외,경기,경기도 가상 송파구,빌라,150000000,90000000,2026-12-08,진행 예정,",
    "DEMO-MISSING,경매,가상 감정가 결측,서울,서울 강동구,빌라,,90000000,2026-12-08,진행 예정,",
  ];
  const output = reviewImport([header, ...rows].join("\n"), "가상.csv", { asOf });
  assert.equal(output.meta.count, 6);
  assert.deepEqual(output.candidates.map(lot => lot.id), ["DEMO-SAMPLE", "DEMO-OTHER"]);
  assert.deepEqual(output.excluded, { "종료·변경 또는 기일 경과": 2, "관심 조건 밖": 1, "감정가 미확인": 1 });
  assert.equal(output.candidates[0].sourceStatus, "진행 예정");
  assert.equal(output.candidates[0].sourceUrl, "https://example.org/demo");
  assert.equal(output.candidates[0].demo, true);
  assert.equal(output.candidates[0].active, true);
});

test("가상 물건 총비용 1억 200만원에서 대출 7천만원 차감 시 3,200만원, 200만원 초과", () => {
  const { candidates } = reviewImport([header, sample].join("\n"), "가상.csv", { asOf });
  const amount = calculateFunding(costs);
  assert.deepEqual(amount, { gross: 102_000_000, cash: 32_000_000, limit: 30_000_000, excess: 2_000_000, within: false });
  assert.equal(decision(candidates[0], amount, {}).result, "자기자금 한도 초과");
});

test("실제 가용자금 8천만원은 한도를 2,400만원으로 줄이고, 미확인 금액을 0으로 처리하지 않는다", () => {
  assert.equal(calculateFunding({ ...costs, capital: 80_000_000 }).limit, 24_000_000);
  assert.throws(() => calculateFunding({ ...costs, confirmedLoan: NaN }), /원 단위/);
  assert.throws(() => calculateFunding({ ...costs, confirmedLoan: 91_000_000 }), /입찰가 이하/);
});

test("한도 충족 후보도 확인이 없으면 보류하고, 가정 입찰가가 최저가 미만이면 보류한다", () => {
  const { candidates: [lot] } = reviewImport([header, sample].join("\n"), "가상.csv", { asOf });
  const funding = calculateFunding({ ...costs, confirmedLoan: 73_000_000 });
  const checks = { source: true, price: true, rights: true, funding: true };
  assert.equal(decision(lot, funding, checks).result, "모의 검토 통과");
  assert.equal(decision(lot, funding, { ...checks, rights: false }).result, "검토 보류");
  assert.equal(decision({ ...lot, active: false }, funding, checks).result, "검토 보류");
  assert.equal(decision(lot, { ...funding, belowMinimum: true }, checks).result, "검토 보류");
});

test("조건 일치 0건과 읽기 실패는 별도 경로를 사용한다", () => {
  const outside = sample.replace("150000000", "301000000");
  assert.equal(reviewImport([header, outside].join("\n"), "outside.csv", { asOf }).candidates.length, 0);
  assert.throws(() => reviewImport("잘못된 CSV", "bad.csv", { asOf }), /1~10,000건/);
});

const verifiedAt = new Date("2026-12-10T22:00:00+09:00");
const scopes = Object.fromEntries(["중랑구", "송파구", "서초구", "강동구"].map(district => [district, {
  status: "ok", received: 0, matched: 0,
}]));
const official = (lots, scope = scopes, collectionStatus = "ok") => JSON.stringify({
  format: "bossauction-official-v1", collectedAt: "2026-12-10T22:00:00+09:00", collectionStatus, lots, scope,
});
const officialRow = {
  id: "ONBID-TEST-001-234", sourcePropertyId: "TEST-001", sourceTermId: "234",
  channel: "public", title: "검증용 오금동 빌라", region: "서울특별시", location: "서울특별시 송파구 오금동",
  district: "송파구", type: "빌라", sourceStatus: "입찰중", appraisal: 150_000_000, minimum: 85_000_000,
  date: "2026-12-11", bidStartAt: "2026-12-10T12:00:00+09:00", bidEndAt: "2026-12-11T17:00:00+09:00",
  flags: ["지분 매각"],
};
const matchedScope = { ...scopes, 송파구: { status: "ok", received: 3, matched: 1 } };

test("공식 수집본의 성공 0건과 실패를 구분한다", () => {
  assert.equal(reviewImport(official([]), "success", { now: verifiedAt }).meta.official.status, "ok");
  const failed = Object.fromEntries(Object.keys(scopes).map(key => [key, { status: "error", reason: "NETWORK_ERROR" }]));
  assert.equal(reviewImport(official([], failed, "error"), "failed", { now: verifiedAt }).meta.official.status, "error");
  assert.throws(() => reviewImport(official([officialRow]), "mismatch", { now: verifiedAt }), /집계/);
});

test("공매조건 식별자와 마감 시각을 보존하고 당일 마감 경과를 거른다", () => {
  const { candidates: [lot] } = reviewImport(official([officialRow], matchedScope), "official", { now: verifiedAt });
  assert.equal(lot.official.termId, "234");
  assert.ok(decision(lot, null, {}).reasons.includes("지분 매각"));
  const expired = reviewImport(official([officialRow], matchedScope), "official", {
    now: new Date("2026-12-11T17:00:00+09:00"),
  });
  assert.equal(expired.candidates.length, 0);
  assert.equal(expired.excluded["입찰 마감"], 1);
});
