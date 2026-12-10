#!/usr/bin/env python3
"""Official Onbid real estate: bounded, manual, read-only preview. Never bids."""
import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://apis.data.go.kr/B010003/OnbidRlstListSrvc2/getRlstCltrList2"
CATALOG = "https://www.data.go.kr/data/15157207/openapi.do"
PROPERTY_CODES = {"0007","0010","0005","0004","0002","0003","0006","0008","0011","0013"}
IDENTIFIER = re.compile(r"^[0-9A-Za-z_-]+$")

class ContractError(ValueError):
    pass

def items_from(payload):
    if not isinstance(payload, dict):
        raise ContractError("JSON root must be object")
    root = payload.get("response", payload)
    if not isinstance(root, dict):
        raise ContractError("Unexpected response wrapper")
    header = root.get("header") or {}
    if not isinstance(header, dict):
        raise ContractError("Invalid header")
    code = str(header.get("resultCode","")).strip()
    if code and code not in {"00","0","000","NORMAL_SERVICE"}:
        raise ContractError("API returned error code")
    body = root.get("body")
    if not isinstance(body, dict):
        raise ContractError("Missing body")
    items = body.get("items")
    if isinstance(items, dict):
        items = items.get("item",items.get("items"))
    if items is None:
        if str(body.get("totalCount",0)) in ("0","0.0"):
            return []
        raise ContractError("Nonzero total without rows")
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list) or any(not isinstance(x,dict) for x in items):
        raise ContractError("Unknown items schema")
    return items

def field(obj, name):
    val = obj.get(name)
    return str(val).strip() if val is not None and str(val).strip() else None

def won(value):
    if value is None:
        return None
    value = str(value).strip().replace(",","")
    if not re.fullmatch(r"[0-9]+",value):
        raise ContractError("Non-numeric price")
    return int(value)

def normalized(row,when):
    lot,condition = field(row,"cltrMngNo"),field(row,"pbctCdtnNo")
    if not lot or not IDENTIFIER.fullmatch(lot):
        raise ContractError("Missing or invalid property identifier")
    if condition and not IDENTIFIER.fullmatch(condition):
        raise ContractError("Invalid condition identifier")
    appraisal,minimum = won(field(row,"apslEvlAmt")),won(field(row,"lowstBidPrcIndctCont"))
    ratio = round((1-minimum/appraisal)*100,2) if appraisal and minimum is not None else None
    address = " ".join(filter(None,[field(row,x) for x in ("lctnSdnm","lctnSggnm","lctnEmdNm")])) or None
    return {"id":"onbid:"+lot+(":"+condition if condition else ""),
      "source":"ONBID_OFFICIAL","catalog_url":CATALOG,
      "cltrMngNo":lot,"pbctCdtnNo":condition,"title":field(row,"onbidCltrNm"),
      "address":address,"pnu":field(row,"ltnoPnu"),
      "appraised_price_krw":appraisal,"minimum_bid_krw":minimum,
      "appraisal_discount_pct":ratio,"bid_start":field(row,"cltrBidBgngDt"),
      "bid_end":field(row,"cltrBidEndDt"),"observed_at_utc":when,
      "legal_review":"NOT_VERIFIED","investment_verdict":"NOT_EVALUATED"}

def snapshot(payloads,when):
    lots = [normalized(row,when) for p in payloads for row in items_from(p)]
    keys=[x["id"] for x in lots]
    if len(keys)!=len(set(keys)):
        raise ContractError("Duplicate source identifiers")
    return {"schema_version":1,"mode":"READ_ONLY_UNVERIFIED","source":CATALOG,
      "observed_at_utc":when,"count":len(lots),"lots":lots,
      "notice":"Not rights checked, geocoded, independently priced, or eligible for auto-bidding."}

def get_page(key,page,count,property_code,private_sale):
    query=urllib.parse.urlencode({"serviceKey":key,"pageNo":page,"numOfRows":count,
       "resultType":"json","prptDivCd":property_code,"pvctTrgtYn":private_sale})
    request=urllib.request.Request(URL+"?"+query,headers={"Accept":"application/json","User-Agent":"EdwardOnbidReadOnly/0.1"})
    with urllib.request.urlopen(request,timeout=15) as response:
        if response.status!=200:
            raise ContractError("Non-success HTTP status")
        raw=response.read(1000001)
    if len(raw)>1000000:
        raise ContractError("Oversize response")
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeError,json.JSONDecodeError):
        raise ContractError("Invalid JSON response")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pages",type=int,default=1)
    p.add_argument("--page-size",type=int,default=5)
    p.add_argument("--property-code",default="0007")
    p.add_argument("--private-sale",choices=["Y","N"],default="N")
    p.add_argument("--output",type=Path,default=Path("onbid-preview.json"))
    p.add_argument("--fixture",type=Path,help="offline fixture: no key/network needed")
    a=p.parse_args(argv)
    if not 1<=a.pages<=2 or not 1<=a.page_size<=10 or a.property_code not in PROPERTY_CODES:
        p.error("Only 1-2 pages, 1-10 rows, recognized property code allowed")
    if a.output.exists():
        p.error("Refusing to replace existing file")
    if not a.fixture and not os.environ.get("ONBID_SERVICE_KEY"):
        p.error("ONBID_SERVICE_KEY missing")
    try:
        payloads=([json.loads(a.fixture.read_text(encoding="utf-8"))] if a.fixture else
          [get_page(os.environ["ONBID_SERVICE_KEY"],i,a.page_size,a.property_code,a.private_sale)
           for i in range(1,a.pages+1)])
        when=dt.datetime.now(dt.timezone.utc).isoformat()
        report=snapshot(payloads,when)
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("x",encoding="utf-8") as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
            f.write("\n")
        print("READ_ONLY_PREVIEW count="+str(report["count"]))
        return 0
    except (ContractError,ValueError,OSError,UnicodeError,TimeoutError) as exc:
        # Exceptions from urllib may contain the full URL including secret query.
        print("FAIL_CLOSED type="+type(exc).__name__,file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
