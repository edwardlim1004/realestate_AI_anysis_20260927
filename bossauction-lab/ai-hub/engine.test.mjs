import test from "node:test";
import assert from "node:assert/strict";
import {matchComplex,research,historicalPosition,rightNames} from "./engine.js";
const subject={id:"onbid:TEST",channel:"public",districtCode:"11200",apt:"금호삼성래미안",dong:"금호동1가",jibun:"1500",area:59.9,
 minimumBid10k:90000,appraisal10k:125000,verifiedSource:true};
const c={name:"금호삼성래미안",dong:"금호동1가",jibun:"1500",size:60,last12_count:11,last12_median:160000,last_sale_month:"202609",jeonse_last12_count:16,jeonse_last12_median:59925};
const doc={schema:1,district:"성동구",district_code:"11200",cutoff_month:"202610",generated_kst:"2026-12-08",source_digest:"abcdef",
 coverage:{missing_scopes:0,sale_months:60,scopes_verified:120},complexes:[c]};
const rights=Object.fromEntries([...rightNames,"official_notice"].map(k=>[k,true]));
const params={acquisition10k:3000,repair10k:1000,eviction10k:500,carrying10k:300,tax10k:500,saleFeePct:2,targetProfit10k:15000};
test("identifies exact same complex parcel and size bin",()=>assert.equal(matchComplex(doc,subject).status,"EXACT_BIN_MATCH"));
test("rejects neighbor complex",()=>assert.equal(matchComplex(doc,{...subject,jibun:"999"}).status,"NO_MATCH"));
test("stops incomplete legal documentation",()=>assert.equal(research(subject,doc,{},params).bid_limit,null));
test("confirmed evidence produces only research ceiling",()=>{const x=research(subject,doc,rights,params);assert.equal(x.decision,"RESEARCH_READY_ONLY");assert.equal(x.can_bid,false);assert.equal(x.investment_recommendation,false);assert.ok(x.bid_limit>0);});
test("missing official provenance blocks",()=>assert.equal(research({...subject,verifiedSource:false},doc,rights,params).bid_limit,null));
test("low transaction count blocks",()=>assert.equal(research(subject,{...doc,complexes:[{...c,last12_count:2}]},rights,params).bid_limit,null));
test("missing source scope blocks",()=>assert.equal(research(subject,{...doc,coverage:{...doc.coverage,missing_scopes:1}},rights,params).bid_limit,null));
test("unmatched court and onbid series never mix",()=>assert.equal(historicalPosition({provider:"ONBID",property_type:"APT",region:"SEOUL",metric:"sale_ratio",value:80},Array.from({length:30},(_,i)=>({provider:"COURT",property_type:"APT",region:"SEOUL",metric:"sale_ratio",value:i}))).status,"INSUFFICIENT_HISTORY"));
test("historical percentile requires 24 comparable periods",()=>assert.equal(historicalPosition({provider:"ONBID",property_type:"APT",region:"SEOUL",metric:"sale_ratio",value:80},Array.from({length:23},(_,i)=>({provider:"ONBID",property_type:"APT",region:"SEOUL",metric:"sale_ratio",value:i}))).status,"INSUFFICIENT_HISTORY"));
test("shock downside scenario computes net profit",()=>{const x=research(subject,doc,rights,params);assert.equal(x.scenarios.length,3);assert.ok(x.scenarios[2].net_profit_at_min_bid_10k<x.scenarios[0].net_profit_at_min_bid_10k)});
