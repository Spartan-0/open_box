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

def collect(ticker):
    """Provider response is transient; output carries timing and status."""
    if not TICKER.fullmatch(ticker):
        raise ValueError("Unsupported symbol")
    collected=datetime.now(timezone.utc)
    snapshot={"ticker":ticker.upper(),"collected_at":collected.isoformat(),
        "provider":"Yahoo Finance via yfinance", "status":"unavailable", "articles":[],
        "use":"Recent research context only. Ticker-associated headlines are not independently verified or necessarily about the company. Do not use as historical observations or redistribute without permission."}
    try:
        import yfinance as yf
        snapshot["articles"]=normalize(yf.Ticker(ticker).get_news(count=12,tab="all"),collected)
        snapshot["status"]="available" if snapshot["articles"] else "empty"
    except Exception as err:
        snapshot["error_type"]=type(err).__name__
    return snapshot

EVENT_TAGS = {
    "leadership": r"\b(ceo|executive|resign\w*|succession)\b",
    "contract or partnership": r"\b(contract\w*|partnership\w*|deal|new order\w*)\b",
    "demand contraction": r"\b(cancel\w*|weak demand|order cut|layoff\w*)\b",
    "regulatory/legal": r"\b(lawsuit|litigation|regulat\w*|tariff\w*|investigation|export restriction\w*)\b",
    "supply disruption": r"\b(shortage\w*|disrupt\w*|outage\w*|production halt)\b",
    "cost change": r"\b(material\w*|input cost\w*|price increase|cost increase)\b",
    "earnings/guidance": r"\b(earnings|revenue|profit|quarterly|guidance)\b",
    "product announcement": r"\b(launch\w*|new product|new chip)\b",
}
def event_context(snapshot):
    """Publish only derived event tags and provenance links, not headlines or article content."""
    rows=[]
    for a in snapshot["articles"]:
        tags=[name for name,expr in EVENT_TAGS.items() if re.search(expr,a["headline"],re.I)]
        rows.append({"published_at":a["published_at"],"publisher":a["publisher"],"url":a["url"],"tags":tags or ["unclassified"]})
    return {"status":snapshot["status"],"collected_at":snapshot["collected_at"],
            "provider":snapshot["provider"],"events":rows,
            "note":"Headlines associated with the symbol by the provider; tags are unverified hypotheses, not confirmed events."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ticker")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if not TICKER.fullmatch(a.ticker):
        p.error("Use a supported ticker symbol, not a URL.")
    snapshot=collect(a.ticker)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(snapshot,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(f"Recent-news collection: {snapshot['status']} ({len(snapshot['articles'])} dated records); source links in run artifact.")
if __name__=="__main__":
    main()
