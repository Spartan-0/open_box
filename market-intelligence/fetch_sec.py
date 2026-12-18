"""Retrieve public SEC filing metadata and company facts, separate from model features."""
import argparse
import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cik", help="Company CIK (digits only)")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if not a.cik.isdigit() or len(a.cik) > 10:
        p.error("CIK must have at most 10 digits.")
    contact = os.environ.get("SEC_USER_AGENT", "").strip()
    if not contact or "@" not in contact:
        p.error("Set SEC_USER_AGENT locally to your app name and contact email; never commit it.")
    cik = a.cik.zfill(10)
    a.out.mkdir(parents=True, exist_ok=True)
    paths = {"submissions": f"https://data.sec.gov/submissions/CIK{cik}.json",
             "companyfacts": f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"}
    for name, url in paths.items():
        req = Request(url, headers={"User-Agent": contact, "Accept": "application/json"})
        with urlopen(req, timeout=30) as response:
            data = json.load(response)
        (a.out / f"{cik}_{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        time.sleep(0.5)
    print("Saved raw SEC data. Account for acceptance timestamps, amendments and restatements before using in features.")


if __name__ == "__main__":
    main()
