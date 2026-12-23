import {research,matchComplex,rightNames,fmt,historicalPosition} from "./engine.js";
const $=id=>document.getElementById(id);let doc=null,report=null;
const label={registry:"등기사항·선순위권리",tenancy:"임대차·보증금·대항력",possession:"점유·명도",sale_terms:"매각 특별조건",tax_arrears:"체납·인수부담",building_register:"건축물대장",parcel_match:"실제 필지·건축물 일치"};
for(const key of rightNames){const l=document.createElement("label"),cb=document.createElement("input");l.className="check";cb.type="checkbox";cb.id="check_"+key;l.append(cb,document.createTextNode(label[key]));$("checks").append(l)}
const n=id=>{const e=$(id);return e.value.trim()===""?NaN:Number(e.value)},v=id=>$(id).value.trim();
$("mode").onchange=()=>{$("file").style.display=v("mode")==="file"?"block":"none"};
$("load").onclick=async()=>{doc=null;$("sourceState").textContent="미연결";$("sourceMsg").textContent="연결 중";
 try{const cd=v("district");if(!/^\d{5}$/.test(cd))throw Error("코드 5자리 필요");let data;
 if(v("mode")==="file"){const f=$("file").files[0];if(!f||f.size>2000000)throw Error("2MB 이하 JSON 파일 필요");data=JSON.parse(await f.text())}
 else{const res=await fetch("../../long-term-value/data/"+cd+".json",{cache:"no-store"});if(!res.ok)throw Error("HTTP "+res.status);data=await res.json()}
 if(data.schema!==1||data.district_code!==cd||!data.source_digest||!Array.isArray(data.complexes))throw Error("스냅샷 데이터 계약 불일치");
 doc=data;$("sourceState").textContent=data.district;$("sourceMsg").textContent="자료 기준 "+data.cutoff_month+" · 단지 집계 "+data.complexes.length+"건 · 원자료 결측 "+data.coverage?.missing_scopes+"개";
 }catch(e){$("sourceMsg").textContent="연결 실패: "+e.message}};
$("run").onclick=()=>{const subject={id:v("lotId"),channel:v("channel"),districtCode:v("district"),apt:v("apt"),dong:v("dong"),jibun:v("jibun"),area:n("area"),minimumBid10k:n("minimum"),appraisal10k:n("appraisal"),verifiedSource:$("verified").checked};
 const rights=Object.fromEntries(rightNames.map(k=>[k,$("check_"+k).checked]));rights.official_notice=$("latest").checked;
 const params={acquisition10k:n("acquisition"),repair10k:n("repair"),eviction10k:n("eviction"),carrying10k:n("carrying"),tax10k:n("tax"),saleFeePct:n("fee"),targetProfit10k:n("profit")};
 report=research(subject,doc,rights,params);
 $("matchState").textContent=matchComplex(doc,subject).status;
 const target=$("result");target.textContent="";const title=document.createElement("h3");title.textContent=report.decision==="RESEARCH_READY_ONLY"?"가격 연구 가능 · 실입찰 승인 아님":"보류 · 검증 자료 부족";target.append(title);
 const p=document.createElement("p");p.textContent="동일 단지 최근 매매 중위가격: "+fmt(report.comparables?.last12_median)+" / 12개월 표본 "+(report.comparables?.last12_count??"미확인")+"건 / 감정가 대비 가격차 "+(report.appraisal_discount_pct??"미확인")+"%";target.append(p);
 if(report.bid_limit!==null){const x=document.createElement("p");x.textContent="가정 기반 연구 상한금액: "+fmt(report.bid_limit)+" (실제 입찰가 추천 아님)";target.append(x)}
 if(report.scenarios.length){const tab=document.createElement("table"),head=document.createElement("tr");for(const s of ["매각가격 하락","매각대금","최저가 기준 순손익"]){const h=document.createElement("th");h.textContent=s;head.append(h)}tab.append(head);for(const row of report.scenarios){const tr=document.createElement("tr");for(const t of [row.change_pct+"%",fmt(row.exit_10k),fmt(row.net_profit_at_min_bid_10k)]){const td=document.createElement("td");td.textContent=t;tr.append(td)}tab.append(tr)}target.append(tab)}
 if(report.reason.length){const ul=document.createElement("ul");for(const s of report.reason){const li=document.createElement("li");li.textContent=s;ul.append(li)}target.append(ul)}
 const cap=document.createElement("p");cap.className="muted";cap.textContent="5년 스냅샷 기준 "+(report.source?.cutoff_month??"미연결")+" / 미래가격 및 권리 적합성 미확정 / 자동 입찰·거래 불가";target.append(cap)};
$("export").onclick=()=>{if(!report)return alert("먼저 분석하세요.");const blob=new Blob([JSON.stringify(report,null,2)],{type:"application/json"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="edward-auction-research.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),500)};
