import { escapeHTML, MAX_IMPORT_BYTES } from "../core.js";
import { calculateFunding, decision, kstDate, reviewImport } from "./model.js";

const $ = id => document.getElementById(id);
const form = $("review-form");
const money = value => Number.isFinite(value) ? `${value.toLocaleString("ko-KR")}원` : "미확인";
const fundingFields = ["capital", "bid", "acquisition", "repairs", "assumedLiabilities", "reserve", "confirmedLoan"];
let batch;
let selected;
let reportText;

function importBatch(text, name, demo = false) {
  batch = undefined;
  selected = undefined;
  reportText = undefined;
  $("review").hidden = true;
  $("lots").replaceChildren();
  $("official-status").hidden = true;
  const status = $("import-status");
  try {
    batch = reviewImport(text, name, { demo });
    const excluded = Object.entries(batch.excluded).map(([reason, count]) => `${reason} ${count}건`);
    status.className = "notice";
    const count = batch.meta.official?.status === "error" ? "후보 수 미확인"
      : `${batch.meta.count}건 읽음 · 후보 ${batch.candidates.length}건`;
    status.textContent = `${demo ? "가상 데이터" : batch.meta.name} · ${count}${excluded.length ? " · " + excluded.join(" · ") : ""}`;
    if (batch.meta.official) renderOfficialStatus(batch.meta.official);
    if (!batch.candidates.length) {
      const apiStatus = batch.meta.official?.status;
      $("lots").textContent = apiStatus === "error" ? "온비드 수집에 실패했습니다."
        : apiStatus === "partial" ? "조회된 범위에 후보가 없습니다. 일부 지역은 수집을 완료하지 못했습니다."
        : "불러온 자료에 조건을 충족하는 현재 후보가 없습니다.";
    }
    batch.candidates.forEach((lot, index) => addLot(lot, index));
    if (batch.candidates.length) selectLot(0);
  } catch (error) {
    status.className = "notice error";
    status.textContent = `가져오기 실패 · ${error.message}`;
    $("lots").textContent = "파일 형식을 확인하고 다시 불러오세요.";
  }
}

function node(tag, text) {
  const element = document.createElement(tag);
  element.textContent = text;
  return element;
}

function renderOfficialStatus(official) {
  const container = $("official-status");
  container.hidden = false;
  container.className = "provenance";
  const label = { ok: "전체 지역 조회 성공", partial: "일부 지역 미완료", error: "온비드 수집 실패" }[official.status];
  container.replaceChildren(node("p", `${label} · 수집 ${official.collectedAt}${official.stale ? " · 36시간 경과" : ""}`));
  const list = document.createElement("ul");
  for (const row of official.scopes) {
    const result = row.status === "error" ? row.reason || "조회 실패"
      : `API ${row.received}건 · 조건 일치 ${row.matched}건${row.status === "partial" ? " · 일부 누락" : ""}`;
    const counts = row.categories.map(([name, count]) => `${name} ${count}건`).join(", ");
    const item = node("li", `${row.district} · ${result}`);
    if (counts) item.append(node("div", counts));
    list.append(item);
  }
  container.append(list, node("p", `국토부 실거래 조회 성공 ${official.marketSuccess}/${official.marketTotal}건 · 최근 마감된 3개월`));
  if (official.marketSummary.length) {
    const market = document.createElement("ul");
    for (const row of official.marketSummary) {
      market.append(node("li", `${row.district} ${row.kind} · 유효 신고 ${row.sampleCount}건 · ${row.monthsComplete}/3개월 조회`));
    }
    container.append(market);
  }
}

function renderOfficialLot(lot) {
  const container = $("market-info");
  container.hidden = !lot.official;
  container.replaceChildren();
  if (!lot.official) return;
  const data = lot.official;
  container.className = "provenance";
  container.append(node("p", `물건관리번호 ${data.propertyId} · 공매조건번호 ${data.termId}`));
  container.append(node("p", `입찰 ${data.startsAt} ~ ${data.endsAt} · 원문 수정 ${data.modifiedAt || "미제공"}`));
  if (data.buildingArea) container.append(node("p", `온비드 건물면적 ${data.buildingArea}㎡`));
  if (data.flags.length) container.append(node("p", `원문 대조 항목 · ${data.flags.join(" · ")}`));
  const source = node("a", "온비드에서 물건관리번호로 찾아보기");
  source.href = "https://www.onbid.co.kr/";
  source.target = "_blank";
  source.rel = "noopener noreferrer";
  container.append(source, node("h3", "같은 법정동·주택유형 실거래"));
  if (!data.bands.length) {
    container.append(node("p", data.marketStatus === "ok" ? "구간별 유효 거래가 3건 미만입니다." : "실거래 자료 수집이 미완료 상태입니다."));
    return;
  }
  container.append(node("p", `${data.marketPeriod || "기간 미제공"} · 전용면적 구간별 신고가${data.marketStatus === "partial" ? " · 일부 월 조회 미완료" : ""}`));
  const list = document.createElement("ul");
  for (const band of data.bands) {
    const range = band.areaTo === null ? `${band.areaFrom}㎡ 이상` : `${band.areaFrom}~${band.areaTo}㎡ 미만`;
    list.append(node("li", `${range} · ${band.sampleCount}건 · 중위 ${money(band.medianPrice)} · 범위 ${money(band.minPrice)}~${money(band.maxPrice)} · 최근 ${band.lastContract}`));
  }
  container.append(list);
}

function addLot(lot, index) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lot";
  button.setAttribute("aria-pressed", "false");
  button.textContent = lot.title;
  const detail = document.createElement("span");
  detail.textContent = `${lot.district} · ${lot.type} · ${money(lot.appraisal)}${lot.demo ? " · 가상" : ""}`;
  button.append(detail);
  button.addEventListener("click", () => selectLot(index));
  $("lots").append(button);
}

function selectLot(index) {
  selected = batch.candidates[index];
  for (const [i, button] of [...$("lots").children].entries()) button.setAttribute("aria-pressed", String(i === index));
  $("review").hidden = false;
  $("lot-title").textContent = selected.title;
  const provenance = $("provenance");
  const sourceDate = typeof batch.meta.asOf === "string" ? batch.meta.asOf.slice(0, 80) : "미제공";
  provenance.className = "provenance";
  provenance.textContent = `${selected.demo ? "가상 물건 · " : ""}${selected.channel === "court" ? "법원경매" : "공매"} · ID ${selected.id} · ${selected.location || selected.region} · 기일 ${selected.date || "미확인"} · 원문 상태 ${selected.sourceStatus || "미확인"} · 최저가 ${money(selected.minimum)} · 자료 기준 ${sourceDate}`;
  if (selected.sourceUrl) {
    const anchor = document.createElement("a");
    anchor.href = selected.sourceUrl;
    anchor.target = "_blank";
    anchor.rel = "noreferrer noopener";
    anchor.textContent = "입력 자료의 원문 링크 열기";
    provenance.append(document.createElement("br"), anchor);
  }
  renderOfficialLot(selected);
  form.reset();
  form.elements.capital.value = "100000000";
  form.elements.bid.value = selected.minimum ?? "";
  if (selected.demo && selected.id === "DEMO-REVIEW-1") {
    Object.assign(form.elements.acquisition, { value: "3000000" });
    Object.assign(form.elements.repairs, { value: "7000000" });
    Object.assign(form.elements.assumedLiabilities, { value: "0" });
    Object.assign(form.elements.reserve, { value: "2000000" });
    Object.assign(form.elements.confirmedLoan, { value: "70000000" });
  }
  updateDecision(new FormData(form));
}

function updateDecision(data) {
  if (!selected) return;
  let funding = null;
  let failure = "";
  const inputs = Object.fromEntries(fundingFields.map(key => [key, data.get(key) === "" ? NaN : Number(data.get(key))]));
  if (fundingFields.every(key => Number.isFinite(inputs[key]))) {
    try {
      funding = calculateFunding(inputs);
      funding.belowMinimum = Number.isSafeInteger(selected.minimum) && inputs.bid < selected.minimum;
    } catch (error) {
      failure = error.message;
    }
  }
  const checks = Object.fromEntries(["source", "price", "rights", "funding"].map(key => [key, data.has(key)]));
  const evaluated = decision(selected, funding, checks);
  const label = (selected.demo ? "가상 사례 · " : "") + evaluated.result;
  const amounts = funding ? [
    `총 소요액 ${money(funding.gross)}`, `필요 자기자금 ${money(funding.cash)}`, `건당 한도 ${money(funding.limit)}`,
    ...(funding.excess ? [`초과액 ${money(funding.excess)}`] : []),
  ] : [failure || "미입력 금액이 있어 자기자금을 계산할 수 없습니다."];
  $("decision").className = "notice" + (funding && !funding.within ? " over" : "");
  $("decision").innerHTML = `<strong>${escapeHTML(label)}</strong><p class="report-number">${escapeHTML(amounts.join(" · "))}</p>`
    + (evaluated.reasons.length ? `<ul>${evaluated.reasons.map(reason => `<li>${escapeHTML(reason)}</li>`).join("")}</ul>` : "");
  reportText = [
    "BossAuction Lab · 경공매 후보 검토", label,
    `검토 기준 ${batch.asOf} KST · 입력 자료 ${batch.meta.name}`,
    `자료 기준 ${typeof batch.meta.asOf === "string" ? batch.meta.asOf.slice(0, 80) : "미제공"} · ${batch.meta.count}건 중 후보 ${batch.candidates.length}건`,
    ...Object.entries(batch.excluded).map(([reason, count]) => `${reason} ${count}건`),
    `${selected.channel === "court" ? "법원경매" : "공매"} · ${selected.id} · ${selected.title}`,
    selected.location || selected.region, `기일 ${selected.date || "미확인"} · 원문 상태 ${selected.sourceStatus || "미확인"}`,
    `감정가 ${money(selected.appraisal)} · 최저입찰가 ${money(selected.minimum)}`,
    `원문 링크 ${selected.sourceUrl || "미제공"}`,
    ...(selected.official ? [
      `온비드 물건관리번호 ${selected.official.propertyId} · 공매조건번호 ${selected.official.termId}`,
      `입찰 ${selected.official.startsAt} ~ ${selected.official.endsAt}`,
      `원문 수정 ${selected.official.modifiedAt || "미제공"}`,
      ...selected.official.flags,
      ...selected.official.bands.map(band => `동일 법정동 거래 ${band.areaFrom}~${band.areaTo ?? "이상"}㎡ · ${band.sampleCount}건 · 중위 ${money(band.medianPrice)}`),
    ] : []),
    ...amounts, ...evaluated.reasons.map(reason => `확인 필요 · ${reason}`),
  ].join("\n");
  $("report").disabled = false;
}

$("file").addEventListener("change", async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file) return;
  const handle = {};
  activeRead = handle;
  try {
    if (file.size > MAX_IMPORT_BYTES) throw new Error("8MB 이하 파일을 사용하세요.");
    const buffer = await file.arrayBuffer();
    if (activeRead !== handle) return;
    let decoded;
    try { decoded = new TextDecoder("utf-8", { fatal: true }).decode(buffer); }
    catch { decoded = new TextDecoder("euc-kr", { fatal: true }).decode(buffer); }
    importBatch(decoded, file.name);
  } catch (error) {
    if (activeRead !== handle) return;
    importBatch("", file.name);
    $("import-status").textContent = `가져오기 실패 · ${error.message}`;
  }
});
let activeRead;

$("sample").addEventListener("click", () => {
  activeRead = null;
  const tomorrow = new Date(Date.now() + 864e5);
  const header = "물건ID,구분,물건명,지역,소재지,물건용도,감정가_원,최저가_원,매각기일,물건상태";
  const rows = [
    `DEMO-REVIEW-1,경매,가상 방이동 다세대,서울,서울 송파구 방이동,다세대주택,150000000,90000000,${kstDate(tomorrow)},진행예정`,
    `DEMO-REVIEW-2,공매,가상 강동구 아파트,서울,서울 강동구 천호동,아파트,260000000,150000000,${kstDate(tomorrow)},취소`,
  ];
  importBatch([header, ...rows].join("\n"), "가상 검증용 CSV", true);
});

form.addEventListener("input", () => {
  $("decision").className = "notice";
  $("decision").textContent = "입력이 바뀌었습니다. 검토 결과를 갱신하세요.";
  $("report").disabled = true;
});
form.addEventListener("submit", event => {
  event.preventDefault();
  updateDecision(new FormData(form));
});
$("report").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([reportText], { type: "text/plain;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "경공매-후보-검토.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

const bundled = $("bundled-snapshot");
if (bundled?.textContent) importBatch(bundled.textContent, "Actions 온비드 수집본");
