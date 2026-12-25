r"""
Nile Crest Capital - daily loader (based on the proven Cairo loader).
Takes today's CSV (egypt_listings_<today>.csv) -> stg_listings_raw
-> cleans into fact_listings_clean. Re-running the same day is safe:
today's rows are deleted from both tables before the reload.

Place this file in C:/Users/Free-Comp/nile-crest next to
scraper_nile_crest_v2.py (data_raw lives one level below it).

Requires: pandas, sqlalchemy, pyodbc, ODBC Driver 17 for SQL Server
(same setup as the Cairo loader, proven live on this PC 2026-12-01).
"""
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

SERVER = r"YOUR_SERVER_NAME"   # set to your SQL Server instance name
DATABASE = "NileCrestRealEstate"
# Project root = the folder holding data_raw (nile-crest).
_HERE = Path(__file__).parent
BASE = _HERE if (_HERE / "data_raw").exists() else _HERE.parent

engine = create_engine(
    f"mssql+pyodbc://@{SERVER}/{DATABASE}?driver=ODBC+Driver+17+for+SQL+Server&trusted_connection=yes"
)


def main():
    csv_file = BASE / "data_raw" / f"egypt_listings_{date.today().isoformat()}.csv"
    if not csv_file.exists():
        print(f"CSV not found: {csv_file} - run scraper_nile_crest_v2.py first")
        return

    df = pd.read_csv(csv_file)
    today = date.today().isoformat()
    # Safe re-run: remove today's rows first, then append the fresh CSV.
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM dbo.stg_listings_raw WHERE scrape_date = :d"),
            {"d": today},
        )
    df.to_sql("stg_listings_raw", engine, if_exists="append", index=False)
    print(f"Loaded {len(df)} rows to stg_listings_raw")

    # Cleaning (same logic as SQL Block 3: TRY_CAST + price/area filters,
    # price_per_m2 recomputed as price / sqm).
    with engine.begin() as conn:
        conn.execute(
            text(
                "DELETE FROM dbo.fact_listings_clean "
                "WHERE scrape_date = CAST(GETDATE() AS DATE)"
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO dbo.fact_listings_clean
                SELECT DISTINCT
                    listing_id,
                    TRY_CAST(scrape_date AS DATE),
                    LTRIM(RTRIM(area_name)),
                    target_area,
                    compound_name,
                    developer_name,
                    unit_type,
                    TRY_CAST(price_egp AS FLOAT),
                    TRY_CAST(area_sqm AS FLOAT),
                    TRY_CAST(price_egp AS FLOAT) / NULLIF(TRY_CAST(area_sqm AS FLOAT), 0),
                    TRY_CAST(rooms AS INT),
                    TRY_CAST(bathrooms AS INT),
                    TRY_CAST(down_payment_egp AS FLOAT),
                    TRY_CAST(down_payment_pct AS FLOAT),
                    TRY_CAST(installment_years AS INT),
                    TRY_CAST(delivery_year AS INT),
                    url
                FROM dbo.stg_listings_raw
                WHERE listing_id IS NOT NULL
                  AND scrape_date = CAST(GETDATE() AS DATE)
                  AND TRY_CAST(price_egp AS FLOAT) BETWEEN 300000 AND 200000000
                  AND TRY_CAST(area_sqm AS FLOAT) BETWEEN 30 AND 1000
                """
            )
        )
    print("Cleaning done. Power BI can now Refresh and see today's data.")


if __name__ == "__main__":
    main()
