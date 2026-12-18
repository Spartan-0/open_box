"""Refresh a public, attributed TWSE end-of-day fallback snapshot (no credentials)."""
import argparse, datetime as dt, json, math
from pathlib import Path
from urllib.request import Request, urlopen

PRICE="https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_AVG_ALL"
VALUE="https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL"

def date_iso(value):
    x=str(value)
    try:
        if len(x)==7 and x.isdigit():
            return dt.date(int(x[:3])+1911,int(x[3:5]),int(x[5:])).isoformat()
        if len(x)==8 and x.isdigit(): return dt.date(int(x[:4]),int(x[4:6]),int(x[6:])).isoformat()
        return dt.date.fromisoformat(x).isoformat()
    except ValueError: return None

def load(url):
    req=Request(url,headers={"Accept":"application/json","User-Agent":"Open Box educational market research"})
    with urlopen(req,timeout=45) as response:
        result=json.load(response)
    if not isinstance(result,list): raise ValueError("Unexpected exchange response")
    return result

def latest_prices(rows):
    today=dt.datetime.now(dt.timezone.utc).date().isoformat()
    eligible=[r for r in rows if isinstance(r,dict) and date_iso(r.get("Date")) and date_iso(r["Date"])<=today]
    if not eligible: raise ValueError("No dated observations")
    latest=max(date_iso(r["Date"]) for r in eligible)
    by_code={}
    for r in eligible:
        if date_iso(r["Date"])!=latest: continue
        code=str(r.get("Code","")).strip()
        try:
            close=float(str(r["ClosingPrice"]).replace(",",""))
        except (ValueError,KeyError,TypeError): continue
        if not code or not math.isfinite(close) or close<=0: continue
        by_code[code]={k:r.get(k,"") for k in ["Date","Code","Name","ClosingPrice","MonthlyAveragePrice"]}
    if len(by_code)<100: raise ValueError("Unexpectedly incomplete TWSE snapshot; keeping previous data")
    return latest,list(by_code.values())

def refresh(prices,valuations):
    day,prices=latest_prices(prices)
    rows=[{k:r.get(k,"") for k in ["Date","Code","Name","PEratio","PBratio","DividendYield"]}
          for r in valuations if isinstance(r,dict) and date_iso(r.get("Date"))==day]
    return {"kind":"twse-open-data-snapshot","collected_at":dt.datetime.now(dt.timezone.utc).isoformat(),
        "trading_date":day,"prices":prices,"valuations":rows,
        "source":"Taiwan Stock Exchange — after-market open datasets",
        "source_urls":[PRICE,VALUE,"https://data.gov.tw/en/datasets/11548","https://data.gov.tw/en/datasets/11764"],
        "license":"Open Government Data License, version 1.0 — https://data.gov.tw/license",
        "note":"Daily completed-session observations, not real-time intraday data or investment recommendations."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    prices=load(PRICE)
    try: values=load(VALUE)
    except Exception: values=[]
    snapshot=refresh(prices,values)
    if a.out.exists():
        original=json.loads(a.out.read_text())
        if snapshot["trading_date"]<original.get("trading_date",""):
            raise ValueError("Refusing to overwrite a newer trading date")
        if snapshot["trading_date"]==original.get("trading_date") and not snapshot["valuations"] and original.get("valuations"):
            raise ValueError("Refusing to replace valuations with incomplete data")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    tmp=a.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot,ensure_ascii=False,separators=(",",":"))+"\n")
    tmp.replace(a.out)
    print(f"TWSE snapshot: {snapshot['trading_date']}, {len(snapshot['prices'])} instruments.")

if __name__=="__main__": main()
