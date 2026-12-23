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
  const status = $("import-status");
  try {
    batch = reviewImport(text, name, { demo });
    const excluded = Object.entries(batch.excluded).map(([reason, count]) => `${reason} ${count}건`);
    status.className = "notice";
    status.textContent = `${demo ? "가상 데이터" : batch.meta.name} · ${batch.meta.count}건 읽음 · 후보 ${batch.candidates.length}건${excluded.length ? " · " + excluded.join(" · ") : ""}`;
    if (!batch.candidates.length) $("lots").textContent = "불러온 자료에 조건을 충족하는 후보가 없습니다.";
    batch.candidates.forEach((lot, index) => addLot(lot, index));
    if (batch.candidates.length) selectLot(0);
  } catch (error) {
    status.className = "notice error";
    status.textContent = `가져오기 실패 · ${error.message}`;
    $("lots").textContent = "파일 형식을 확인하고 다시 불러오세요.";
  }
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
