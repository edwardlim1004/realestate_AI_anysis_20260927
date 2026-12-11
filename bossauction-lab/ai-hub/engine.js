// EdwardAuction AI Hub: deterministic evidence-gated valuation, NOT autonomous bidding.
export const rightNames=["registry","tenancy","possession","sale_terms","tax_arrears","building_register","parcel_match"];
export const fmt=n=>Number.isFinite(n)?Math.round(n).toLocaleString("ko-KR")+"만원":"미확인";
const ok=n=>typeof n==="number"&&Number.isFinite(n)&&n>0;
const norm=s=>String(s??"").normalize("NFKC").replace(/\s+/g,"").trim().toLowerCase();
export function matchComplex(doc,subject){
 if(!doc||doc.schema!==1||!Array.isArray(doc.complexes)||doc.district_code!==subject.districtCode)return {status:"INVALID_SOURCE",matches:[]};
 if(!subject.apt||!subject.dong||!subject.jibun||!ok(subject.area))return {status:"MISSING_IDENTITY",matches:[]};
 const matches=doc.complexes.filter(c=>
   norm(c.name)===norm(subject.apt)&&norm(c.dong)===norm(subject.dong)&&
   norm(c.jibun)===norm(subject.jibun)&&Math.abs(Number(c.size)-subject.area)<=2.5
 );
 return {status:matches.length===1?"EXACT_BIN_MATCH":matches.length?"AMBIGUOUS_MATCH":"NO_MATCH",matches};
}
export function research(subject,doc,rights={},params={}){
 const result={decision:"HOLD",reason:[],candidateId:subject.id||null, source:doc?{
    district:doc.district,cutoff_month:doc.cutoff_month,generated_kst:doc.generated_kst,
    digest:doc.source_digest,verified_scopes:doc.coverage?.scopes_verified,missing_scopes:doc.coverage?.missing_scopes
 }:null,comparables:null,scenarios:[],bid_limit:null,legal_opinion:false,investment_recommendation:false,can_bid:false};
 if(!subject.id||subject.channel!=="public"&&subject.channel!=="court")result.reason.push("공식 경공매 식별번호·유형 누락");
 const match=matchComplex(doc,subject);
 if(match.status!=="EXACT_BIN_MATCH")result.reason.push("단지/법정동/지번/면적구간 매칭: "+match.status);
 if(!doc||!doc.source_digest||!doc.coverage||doc.coverage.missing_scopes!==0||
    doc.coverage.sale_months<48)result.reason.push("5년 원천자료 범위 또는 지문 검증 미충족");
 let c=match.matches?.[0];
 if(c){
  result.comparables={name:c.name,dong:c.dong,jibun:c.jibun,size_bin_m2:c.size,
   last12_count:c.last12_count,last12_median_10k:c.last12_median,
   last_sale_month:c.last_sale_month,jeonse_count:c.jeonse_last12_count,
   jeonse_median_10k:c.jeonse_last12_median};
  if(!ok(c.last12_median)||c.last12_count<5)result.reason.push("최근 12개월 거래 표본 5건 미만");
  if(c.last_sale_month&&doc.cutoff_month&&
    ((Number(doc.cutoff_month.slice(0,4))-Number(c.last_sale_month.slice(0,4)))*12+
     Number(doc.cutoff_month.slice(4))-Number(c.last_sale_month.slice(4)))>12)
    result.reason.push("최근 매매 관측 12개월 초과");
 }
 for(const k of rightNames)if(rights[k]!==true)result.reason.push("원문 권리·현장 확인: "+k);
 if(rights.official_notice!==true)result.reason.push("최신 공고·변경·매각조건 확인");
 const bid=Number(subject.minimumBid10k), appraisal=Number(subject.appraisal10k);
 if(!ok(bid))result.reason.push("공식 최저입찰가 미확인");
 if(!(subject.verifiedSource===true))result.reason.push("경공매 원천자료 진위 미확인");
 const acquisition=Number(params.acquisition10k),repair=Number(params.repair10k),eviction=Number(params.eviction10k),
  carrying=Number(params.carrying10k),tax=Number(params.tax10k);
 const costs=[acquisition,repair,eviction,carrying,tax];
 if(costs.some(n=>!Number.isFinite(n)||n<0))result.reason.push("취득·수선·명도·보유·세금 비용 누락");
 const saleFee=Number(params.saleFeePct),targetProfit=Number(params.targetProfit10k);
 if(!(Number.isFinite(saleFee)&&saleFee>=0&&saleFee<=15&&Number.isFinite(targetProfit)&&targetProfit>=0))
  result.reason.push("매각비용·목표이익 입력 오류");
 if(c&&ok(c.last12_median)&&costs.every(n=>Number.isFinite(n)&&n>=0)&&saleFee>=0&&saleFee<=15){
   for(const shock of [-10,-20,-30]){
     const exit=c.last12_median*(1+shock/100);
     const proceeds=exit*(1-saleFee/100);
     result.scenarios.push({change_pct:shock,exit_10k:Math.round(exit),net_profit_at_min_bid_10k:
        ok(bid)?Math.round(proceeds-bid-costs.reduce((a,b)=>a+b,0)):null});
   }
   if(result.reason.length===0){
     const floor=c.last12_median*.8;
     const ceiling=Math.floor(floor*(1-saleFee/100)-costs.reduce((a,b)=>a+b,0)-targetProfit);
     result.bid_limit=Math.max(0,ceiling);
     result.decision="RESEARCH_READY_ONLY";
   }
 }
 if(ok(appraisal)&&ok(bid))result.appraisal_discount_pct=Number(((1-bid/appraisal)*100).toFixed(2));
 return result;
}
export function historicalPosition(observation,history){
 const keys=["provider","property_type","region","metric"];
 if(keys.some(k=>!observation?.[k])||!Number.isFinite(observation.value)||!Array.isArray(history))
    return {status:"INVALID_INPUT",percentile:null};
 const same=history.filter(h=>keys.every(k=>h?.[k]===observation[k])&&Number.isFinite(h.value));
 if(same.length<24)return {status:"INSUFFICIENT_HISTORY",n:same.length,percentile:null};
 const lower=same.filter(h=>h.value<observation.value).length,equal=same.filter(h=>h.value===observation.value).length;
 return {status:"DESCRIPTIVE_ONLY",n:same.length,percentile:Number((100*(lower+.5*equal)/same.length).toFixed(1))};
}
