"""Evidence-gated auction price research; no trading or automatic bidding."""
import math
import statistics
from datetime import date

RIGHTS=("registry","tenancy","possession","encumbrances","sale_terms","taxes","building_register")

def comparable_prices(lot,comparables,asof):
    area=lot.get("area_m2")
    if type(area) not in (int,float) or area<=0 or not math.isfinite(area):
        raise ValueError("Missing valid subject floor area")
    accepted=[]
    for c in comparables:
        try:
            p=float(c["price_krw"])
            a=float(c["area_m2"])
            d=date.fromisoformat(c["contract_date"])
            age=(asof.year-d.year)*12+asof.month-d.month
            if (c.get("source")=="MOLIT_OFFICIAL" and c.get("verified") is True
                and c.get("source_id") and p>0 and math.isfinite(p) and a>0
                and math.isfinite(a) and 0<=age<=18 and abs(a/area-1)<=.20):
                accepted.append((p/a,c["source_id"]))
        except (KeyError,TypeError,ValueError):
            continue
    return accepted

def evaluate(lot,comparables,asof,rights=None,costs=None,notice_verified=False,building_verified=False,liquidity_verified=False,margin=.15):
    if not lot.get("id") or lot.get("source")!="ONBID_OFFICIAL":
        raise ValueError("Official Onbid identity is mandatory")
    if not isinstance(asof,date) or not (0<=margin<=.5):
        raise ValueError("Invalid date or safety margin")
    comp=comparable_prices(lot,comparables,asof)
    out={"lot_id":lot["id"],"comparables_verified":len(comp),
         "status":"INSUFFICIENT_EVIDENCE","valuation_krw":None,
         "research_ceiling_krw":None,"investment_recommendation":None,
         "auto_bid":False,"trading_enabled":False,"blockers":[],
         "evidence_ids":[s for _,s in comp]}
    if len(comp)<5:
        out["blockers"]=["At least five comparable verified transactions required"]
        return out
    med=statistics.median(p for p,_ in comp)
    clean=sorted(p for p,_ in comp if .65*med<=p<=1.35*med)
    if len(clean)<5:
        out["blockers"]=["Excessive outliers in comparables"]
        return out
    area=lot["area_m2"]
    fair=statistics.median(clean)*area
    lo=clean[(len(clean)-1)//4]*area
    hi=clean[(3*(len(clean)-1))//4]*area
    out.update(valuation_krw=round(fair),price_band_krw=[round(lo),round(hi)],
               method="Verified matched transaction median; descriptive, not a forecast",
               comparables_used=len(clean),dispersion_pct=round((hi-lo)/fair*100,1))
    if (hi-lo)/fair>.30:
        out["blockers"]=["Comparable dispersion exceeds 30%"]
        return out
    missing=[k for k in RIGHTS if (rights or {}).get(k)!="VERIFIED_CLEAR"]
    if not notice_verified: missing.append("current official sale notice")
    if not building_verified: missing.append("building register / parcel match")
    if not liquidity_verified: missing.append("exit liquidity")
    expected=("acquisition","repairs","eviction","carrying","taxes")
    for k in expected:
        v=(costs or {}).get(k)
        if type(v) not in (int,float) or v<0 or not math.isfinite(v):
            missing.append("cost: "+k)
    out["blockers"]=missing
    if missing:
        return out
    out["research_ceiling_krw"]=round(max(0,lo*(1-margin)-sum(costs[k] for k in expected)))
    out["status"]="RESEARCH_ONLY_READY"
    out["assumptions"]={"margin":margin,"costs":costs}
    return out

def percentile(observed,history):
    """Only compare same source, type, region and metric, 24+ comparable periods."""
    keys=("source","property_type","region","metric")
    if any(k not in observed for k in keys) or type(observed.get("value")) not in (int,float):
        raise ValueError("Incomplete observation")
    same=[h["value"] for h in history
          if all(h.get(k)==observed[k] for k in keys)
          and type(h.get("value")) in (int,float) and math.isfinite(h["value"])]
    if len(same)<24: return {"status":"INSUFFICIENT_HISTORY","periods":len(same),"percentile":None}
    v=observed["value"]
    return {"status":"DESCRIPTIVE_ONLY","periods":len(same),
            "percentile":round(100*(sum(x<v for x in same)+.5*sum(x==v for x in same))/len(same),1),
            "historical_median":statistics.median(same),
            "caution":"Composition and appraisal-date bias; not property fair value"}
