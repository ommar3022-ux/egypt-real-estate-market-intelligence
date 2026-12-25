"""
Egypt Real Estate - Nile Crest Capital Scraper v2 (Nawy)
---------------------------------------------------------
Fixes vs v1 (all verified by diagnostics on 2026-12-02):
- Sheikh Zayed slug: el-sheikh-zayed (total 581, area 'El Sheikh Zayed')
- North Coast slug:  north-coast-sahel (total 666, parent 'North Coast-Sahel',
  page-1 sub-area 'Ras El Hekma')
- installment_years now reads paymentPlan.numberOfInstallmentYears
  (v1 keys were wrong, the column was empty)
- down_payment_pct now reads paymentPlan.downPaymentPercentage directly
- delivery_year extracted from the unit's readyBy field (v1 fields were None)

Same CSV schema and file name as v1, so the SQL blocks do not change.
Run from the nile-crest folder:
    python scraper_nile_crest_v2.py
"""

import json
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

AREAS = {
    "new-cairo":          ("New Cairo", {"new cairo"}),
    "new-capital-city":   ("New Administrative Capital",
                           {"new capital city", "new administrative capital",
                            "new capital", "new capital gardens"}),
    "el-sheikh-zayed":    ("Sheikh Zayed", {"el sheikh zayed", "sheikh zayed"}),
    "6th-of-october-city": ("6th October", {"6th of october", "6th october",
                                            "6th of october city", "october"}),
    "north-coast-sahel":  ("North Coast", {"north coast-sahel", "north coast",
                                           "ras el hekma"}),
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
OUT_DIR = Path(__file__).parent / "data_raw"
OUT_DIR.mkdir(exist_ok=True)

FIRST_UNIT_PRINTED = False


def get_next_data(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    if r.status_code != 200:
        print(f"HTTP {r.status_code} for {url}")
        return None
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.S)
    if not m:
        print(f"No __NEXT_DATA__ in {url}")
        return None
    return json.loads(m.group(1))["props"]["pageProps"]


def pick(d, *keys):
    if not isinstance(d, dict):
        return None
    for k in keys:
        if d.get(k) not in (None, "", 0):
            return d.get(k)
    return None


def name_of(x):
    return x.get("name") if isinstance(x, dict) else x


def year_of(v):
    """readyBy may be a year, a date, or a string - extract a 4-digit year."""
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)) and 2000 <= int(v) <= 2100:
        return int(v)
    m = re.search(r"(20\d{2})", str(v))
    return int(m.group(1)) if m else None


def unit_to_row(u, target_label):
    global FIRST_UNIT_PRINTED
    plan = u.get("paymentPlan") or {}
    price = plan.get("minPrice")
    sqm = u.get("unitArea")
    if not price or not sqm:
        return None

    if not FIRST_UNIT_PRINTED:
        FIRST_UNIT_PRINTED = True
        print("\n=== DIAGNOSTIC: readyBy raw value ===")
        print("readyBy =", repr(u.get("readyBy")))
        print("=====================================\n")

    area_name = name_of(u.get("area")) or target_label
    down_payment = pick(plan, "minDownPayment", "downPayment")
    down_pct = plan.get("downPaymentPercentage")
    if down_pct is None and down_payment and price:
        down_pct = round(down_payment / price * 100, 2)

    return {
        "listing_id": u.get("id"),
        "scrape_date": date.today().isoformat(),
        "source": "Nawy",
        "area_name": area_name,
        "target_area": target_label,
        "compound_name": name_of(pick(u, "compound", "project", "community")),
        "developer_name": name_of(pick(u, "developer", "developerCompany")),
        "title": u.get("title"),
        "unit_type": name_of(u.get("propertyType")) or u.get("unitType"),
        "price_egp": price,
        "area_sqm": sqm,
        "price_per_m2": round(price / sqm, 2),
        "rooms": u.get("numberOfBedrooms"),
        "bathrooms": u.get("numberOfBathrooms"),
        "down_payment_egp": down_payment,
        "down_payment_pct": down_pct,
        "installment_years": plan.get("numberOfInstallmentYears"),
        "delivery_year": year_of(pick(u, "readyBy", "deliveryYear",
                                      "deliveryDate", "handoverYear")),
        "payment_plan_raw": json.dumps(plan, ensure_ascii=False),
        "url": u.get("shareLink"),
    }


def scrape_area(slug, label, aliases):
    pp = get_next_data(f"https://www.nawy.com/search/apartments-for-sale-in-{slug}")
    if not pp:
        print(f"[{label}] page returned no data - check slug: {slug}")
        return []
    ssr = pp.get("loadedSearchResultsSSR") or {}
    results = ssr.get("results") or []
    rows, rejected = [], 0
    for u in results:
        area = u.get("area") or {}
        names = {(name_of(area) or "").strip().lower(),
                 (area.get("parentAreaName") or "").strip().lower()}
        if not (names & aliases):
            rejected += 1
            continue
        row = unit_to_row(u, label)
        if row:
            rows.append(row)
    print(f"[{label}] total on site: {ssr.get('total')} | "
          f"usable rows: {len(rows)} | rejected (wrong area): {rejected}")
    return rows


all_rows = []
for slug, (label, aliases) in AREAS.items():
    all_rows.extend(scrape_area(slug, label, aliases))
    time.sleep(3)

df = pd.DataFrame(all_rows)
if len(df):
    df = df.drop_duplicates(subset=["listing_id", "scrape_date"])
out_file = OUT_DIR / f"egypt_listings_{date.today().isoformat()}.csv"
df.to_csv(out_file, index=False, encoding="utf-8-sig")
print(f"\nDONE - Saved {len(df)} listings to: {out_file}")
if len(df):
    print("\nListings per target area:")
    print(df["target_area"].value_counts())
    print("\nMedian price per m2 by area:")
    print(df.groupby("target_area")["price_per_m2"].median().sort_values(ascending=False))
    print("\nInstallment years sample (should NOT be empty now):")
    print(df[["target_area", "developer_name", "down_payment_pct",
              "installment_years", "delivery_year"]].head(10).to_string())
    print("\nColumns:", list(df.columns))
