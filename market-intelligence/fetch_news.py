"""Optional recent-news metadata for event research; never backfill into ML history."""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

TICKER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.^=-]{0,14}$")

def normalize(raw, collected_at):
    """Accept newer nested and older flat provider records; require source link and UTC timestamp."""
    result, seen = [], set()
    for entry in raw if isinstance(raw, list) else []:
        if not isinstance(entry, dict):
            continue
        item = entry.get("content", entry)
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        provider = item.get("provider")
        href = item.get("canonicalUrl") or item.get("clickThroughUrl")
        url = href.get("url") if isinstance(href, dict) else item.get("link")
        try:
            if not isinstance(title, str) or not title.strip() or not isinstance(url, str):
                continue
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.netloc:
                continue
            ts = item.get("pubDate", item.get("providerPublishTime"))
            if isinstance(ts, (int, float)) and not isinstance(ts, bool):
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            elif isinstance(ts, str):
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            else:
                continue
            if dt.tzinfo is None or dt > collected_at:
                continue
            if url in seen:
                continue
            seen.add(url)
            result.append({"headline": title.strip()[:300], "url": url[:1500],
                "published_at": dt.astimezone(timezone.utc).isoformat(),
                "publisher": (provider.get("displayName", "Unknown") if isinstance(provider, dict) else item.get("publisher", "Unknown"))})
        except (ValueError, TypeError, OverflowError, OSError):
            continue
    return sorted(result, key=lambda x: x["published_at"], reverse=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticker")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if not TICKER.fullmatch(a.ticker):
        p.error("Use a supported ticker symbol, not a URL.")
    collected=datetime.now(timezone.utc)
    snapshot={"ticker":a.ticker.upper(),"collected_at":collected.isoformat(),
        "provider":"Yahoo Finance via yfinance", "status":"unavailable", "articles":[],
        "use":"Recent research context only. Ticker-associated headlines are not independently verified or necessarily about the company. Do not use as historical observations or redistribute without permission."}
    try:
        import yfinance as yf
        snapshot["articles"]=normalize(yf.Ticker(a.ticker).get_news(count=12,tab="all"),collected)
        snapshot["status"]="available" if snapshot["articles"] else "empty"
    except Exception as err:
        # Do not disclose provider credential data or arbitrary exception text.
        snapshot["error_type"]=type(err).__name__
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(snapshot,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(f"Recent-news collection: {snapshot['status']} ({len(snapshot['articles'])} dated records); source links in run artifact.")
if __name__=="__main__":
    main()
