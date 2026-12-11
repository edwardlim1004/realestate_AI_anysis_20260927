"""Research-only candidate triage. Never recommends or places bids."""
import argparse
import json
from pathlib import Path

def triage(data):
    if data.get("schema_version")!=1 or data.get("mode")!="READ_ONLY_UNVERIFIED":
        raise ValueError("Unrecognized Onbid snapshot")
    lots=data.get("lots")
    if not isinstance(lots,list) or len(lots)>20:
        raise ValueError("Unrecognized batch size")
    result=[]
    for x in lots:
        if not isinstance(x,dict) or not str(x.get("id","")).startswith("onbid:"):
            raise ValueError("Missing Onbid identifier")
        checks=[]
        if not x.get("address"): checks.append("소재지 확인")
        if not x.get("pnu"): checks.append("필지/건축물대장 매칭")
        if x.get("appraised_price_krw") is None or x.get("minimum_bid_krw") is None:
            checks.append("감정가 및 최저입찰가 확인")
        if not x.get("bid_end"): checks.append("입찰일 및 취하/정정 확인")
        checks+=["온비드 공고/매각조건 원문","등기·임대차·점유·권리관계","공식 실거래가 비교",
                 "취득세·수선비·명도비·대출비용","사용자 위험한도 및 최종 승인"]
        result.append({"id":x["id"],"discount_pct_unverified":x.get("appraisal_discount_pct"),
           "review_status":"MANUAL_REVIEW_REQUIRED","missing_checks":checks,
           "automatic_bid_enabled":False,"transaction_enabled":False})
    result.sort(key=lambda x:(x["discount_pct_unverified"] is None,
                 -(x["discount_pct_unverified"] or 0)))
    return {"schema_version":1,"engine":"DETERMINISTIC_RESEARCH_TRIAGE",
       "source_observed_at_utc":data.get("observed_at_utc"),
       "automatic_bids":0,"investment_recommendations":0,"items":result}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("snapshot",type=Path)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(argv)
    if a.output.exists(): p.error("Refusing to overwrite")
    report=triage(json.loads(a.snapshot.read_text(encoding="utf-8")))
    with a.output.open("x",encoding="utf-8") as out:
        json.dump(report,out,indent=2,ensure_ascii=False)
    print("REVIEW_ONLY count="+str(len(report["items"])))
if __name__=="__main__": main()
