# Egypt Real Estate Market Intelligence Dashboard

An end-to-end data pipeline and Power BI dashboard that tracks new-development residential listings across five Egyptian areas — New Cairo, Sheikh Zayed, 6th October, the New Administrative Capital, and the North Coast — to support capital-allocation decisions with tracked market data instead of broker opinions.

## Business questions

1. **Price per m² by area** — which of the five areas are the most and least expensive, and how does price vary by unit type and size?
2. **Effective price after installments** — what is the real price once future installments are discounted (NPV), and which developers look cheap on paper but are expensive in reality, or the opposite?
3. **Price movement over time** — which areas and developers are raising prices, and which listings disappear (likely sold out)?
4. **Developer comparison** — within the same area, how do developers compare on price per m², down payment, installment years, and delivery date?
5. **Investment opportunities** — which listings are priced well below their area median when low effective price, low down payment, longer installments, and near-term delivery are combined?

## Architecture

```
Nawy listing pages
      │  Python scraper (rate-limited, 3s delays, 12 listings/area/day)
      ▼
Daily CSV snapshots (one per collection date)
      │  Python loader (idempotent: same-date reload replaces rows)
      ▼
SQL Server — raw → staging → clean layers, collection date on every record
      │  Star schema + SQL KPI views
      ▼
Power BI dashboard (6 pages: Welcome, Market Overview, Price Trends,
                    Developer Comparison, Investment Opportunities, Recommendation)
      ▲
Windows Task Scheduler — daily unattended run (battery-safe settings)
```

**Key design decisions**

- Every record carries its `scrape_date`, so price movement and disappeared listings are measurable over time.
- Opportunity = price per m² at least 10% below its area median on the latest tracked day.
- NPV effective price discounts equal annual installments at 20%/year, making payment plans of different lengths comparable.
- The scraper respects the source's terms: low request volume (60 listings/day), delays between requests, and no circumvention of access controls.

## Key findings (verified window: 2–19 December 2026, 12 tracked days)

- **Price ladder (median EGP/m²):** North Coast 186K, Sheikh Zayed 125K, 6th October 118K, New Cairo 111K, New Administrative Capital 79K — the North Coast trades at ~2.4× the Capital. Market median: 117.22K EGP/m².
- **Momentum:** market median +1.18% over the window; New Cairo top gainer at +9.56%, North Coast near-flat at +0.51%.
- **Opportunities:** 23 listings screened at ≥10% below their area median, most in the New Administrative Capital (6) and New Cairo (5). Average NPV gap on screened opportunities: −40.56%, showing payment terms move the real price more than headline prices.
- **Headline discount ≠ best deal:** the largest discount (−45.06%, June by SODIC) requires a 92.2% down payment, while financed deals like Ivoire West (−44.29%, 5% down, 10 years) rank higher on NPV effective price.
- **Delivery profile:** ~58% of tracked supply delivers in 2029–2030.

## Dashboard

![Welcome](images/welcome.png)

![Market Overview](images/market-overview.png)

![Price Trends](images/price-trends.png)

![Developer Comparison](images/developer-comparison.png)

![Investment Opportunities](images/investment-opportunities.png)

![Recommendation](images/recommendation.png)

## Repository structure

```
src/scraper_nile_crest.py   Daily collector (5 areas, 12 listings each, rate-limited)
src/load_to_sql.py          CSV → SQL Server loader (idempotent per date)
sql/schema_and_kpis.sql     Raw/staging/clean tables, fact table, median-price view
images/                     Dashboard screenshots
```

## Tech stack

- **Python** — scraper and SQL loader (requests, pandas, pyodbc)
- **SQL Server** — raw/staging/clean layers, star schema, KPI views
- **Power BI + DAX** — six-page dashboard, NPV and opportunity-screening measures
- **Windows Task Scheduler** — daily automated collection and load

## Data limitation (stated honestly)

Automated collection was interrupted after 19 December 2026 when the source began rejecting automated requests. No circumvention was attempted. All figures above cover the verified 12-day window (2–19 December 2026) from a daily sample of 12 listings per area; short-window price movements partly reflect which listings rotate into the daily sample, so direction matters more than exact percentages. The pipeline is built to resume unchanged if an authorized data source becomes available.

## How it runs

1. `scraper` collects the five area pages and writes a dated CSV snapshot.
2. `loader` loads the snapshot into SQL Server staging, then into the clean fact table (re-running a date is safe).
3. Task Scheduler runs both daily; each run appends to a log with an explicit OK/FAILED status.
4. Power BI refreshes from SQL Server; the dashboard's Recommendation page summarizes findings and allocation guidance.
