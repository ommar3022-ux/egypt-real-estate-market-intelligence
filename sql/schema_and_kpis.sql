/* =========================================================
   Nile Crest Capital - Egypt Real Estate
   STEP 2 (SQL Server / SSMS) - run the 4 blocks IN ORDER
   Block 1: setup once (safe to re-run)
   Block 2: load today's CSV  (expected: 36 rows)
   Block 3: cleaning          (expected: 36 clean rows)
   Block 4: check - medians must match the Python run:
            6th October 121138 | New Cairo 102665 | New Capital 77025
   ========================================================= */

-- ============ BLOCK 1: SETUP (once) ============
IF DB_ID('NileCrestRealEstate') IS NULL
    CREATE DATABASE NileCrestRealEstate;
GO
USE NileCrestRealEstate;
GO

-- Raw: exactly as it came from Python (all text, nothing changed)
IF OBJECT_ID('dbo.stg_listings_raw','U') IS NULL
CREATE TABLE dbo.stg_listings_raw (
    listing_id        NVARCHAR(50),
    scrape_date       NVARCHAR(20),
    source            NVARCHAR(50),
    area_name         NVARCHAR(200),
    target_area       NVARCHAR(100),
    compound_name     NVARCHAR(300),
    developer_name    NVARCHAR(300),
    title             NVARCHAR(1000),
    unit_type         NVARCHAR(100),
    price_egp         NVARCHAR(50),
    area_sqm          NVARCHAR(50),
    price_per_m2      NVARCHAR(50),
    rooms             NVARCHAR(20),
    bathrooms         NVARCHAR(20),
    down_payment_egp  NVARCHAR(50),
    down_payment_pct  NVARCHAR(50),
    installment_years NVARCHAR(20),
    delivery_year     NVARCHAR(20),
    payment_plan_raw  NVARCHAR(MAX),
    url               NVARCHAR(1000)
);
GO

-- Clean: typed, Power BI works from here
IF OBJECT_ID('dbo.fact_listings_clean','U') IS NULL
CREATE TABLE dbo.fact_listings_clean (
    listing_id        NVARCHAR(50) NOT NULL,
    scrape_date       DATE NOT NULL,
    area_name         NVARCHAR(200),
    target_area       NVARCHAR(100),
    compound_name     NVARCHAR(300),
    developer_name    NVARCHAR(300),
    unit_type         NVARCHAR(100),
    price_egp         FLOAT,
    area_sqm          FLOAT,
    price_per_m2      FLOAT,
    rooms             INT,
    bathrooms         INT,
    down_payment_egp  FLOAT,
    down_payment_pct  FLOAT,
    installment_years INT,
    delivery_year     INT,
    url               NVARCHAR(1000),
    CONSTRAINT PK_nile_fact PRIMARY KEY (listing_id, scrape_date)
);
GO

-- Median price per m2 by target area and day (Power BI reads this)
CREATE OR ALTER VIEW dbo.vw_median_price_by_area AS
SELECT
    scrape_date,
    target_area,
    COUNT(*) AS listings_count,
    (SELECT DISTINCT PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_m2)
     OVER () FROM dbo.fact_listings_clean f2
     WHERE f2.scrape_date = f.scrape_date AND f2.target_area = f.target_area) AS median_price_per_m2,
    AVG(price_per_m2) AS avg_price_per_m2,
    AVG(price_egp)    AS avg_price,
    AVG(area_sqm)     AS avg_area_sqm
FROM dbo.fact_listings_clean f
GROUP BY scrape_date, target_area;
GO
PRINT 'Setup done';
GO

-- ============ BLOCK 2: LOAD THE CSV ============
-- Change the date in the file name if you load another day's file.
BULK INSERT dbo.stg_listings_raw
FROM 'C:\Users\Free-Comp\nile-crest\data_raw\egypt_listings_2026-12-02.csv'
WITH (FORMAT = 'CSV', FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '\n',
      CODEPAGE = '65001', TABLOCK);
GO
SELECT COUNT(*) AS raw_rows FROM dbo.stg_listings_raw;  -- expected: 36
GO

-- ============ BLOCK 3: CLEANING ============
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
  AND TRY_CAST(price_egp AS FLOAT) BETWEEN 300000 AND 200000000
  AND TRY_CAST(area_sqm AS FLOAT) BETWEEN 30 AND 1000;
GO
SELECT COUNT(*) AS clean_rows FROM dbo.fact_listings_clean;  -- expected: 36
GO

-- ============ BLOCK 4: CHECK (must match Python) ============
SELECT * FROM dbo.vw_median_price_by_area
ORDER BY median_price_per_m2 DESC;
GO
