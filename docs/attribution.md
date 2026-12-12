# Attribution, assistance and distribution

## Source metadata

FRED is the retrieval service. CPIAUCSL and UNRATE originate from the U.S. Bureau of Labor Statistics; FEDFUNDS originates from the Board of Governors of the Federal Reserve System and represents monthly averages of daily figures.

- https://fred.stlouisfed.org/series/CPIAUCSL
- https://fred.stlouisfed.org/series/UNRATE
- https://fred.stlouisfed.org/series/FEDFUNDS
- https://fred.stlouisfed.org/docs/api/terms_of_use.html
- https://fred.stlouisfed.org/legal/

Review current terms and series notes before any redistribution or change of use. The FRED API's required non-endorsement notice is displayed in this application's API documentation. Users of the connected application agree to be bound by the FRED API terms. No API key, provider logo, downloaded response, real serving database or third-party reference collection is distributed here. The dashboard presentation snapshot is described below. Any further redistribution or change of use requires review of the applicable source terms; the project's original-code license does not grant rights to external data.

## What is included

Original project code and project-specific documentation, pinned dependency specifications, clean notebook source and invented synthetic fixtures. Third-party packages remain under their own licenses. The root LICENSE, when selected, applies to original project code/documentation and synthetic fixtures only; external datasets, names, trademarks and dependencies are excluded from that grant.

## Assistance

Felipe Curvelo developed and ran the project using AI tools for implementation guidance, code examples, tests and troubleshooting. Databricks Free Edition/dbt/Airflow/FastAPI integration, quality-gated recovery and bounded backfill were demonstrated. Independent ownership assessment remains a separate milestone.

## Historical dashboard snapshot

For the Streamlit dashboard extension, we chose to distribute a sanitized historical presentation snapshot instead of using only invented dashboard data. Release v0.1.0 remains unchanged and distributed code and invented fixtures without downloaded FRED datasets.

- File: `dashboard/data/published.json`
- Dashboard export timestamp: `2026-12-12T11:21:38.358082+00:00` (UTC)
- Coverage: January 2024–December 2025
- Contents: 72 monthly observations across CPIAUCSL, UNRATE and FEDFUNDS, with selected metadata and existing Gold measures.
- Retrieval service: Federal Reserve Economic Data (FRED), Federal Reserve Bank of St. Louis.
- CPIAUCSL and UNRATE producer: U.S. Bureau of Labor Statistics.
- FEDFUNDS producer: Board of Governors of the Federal Reserve System.

Sources and applicable guidance:

- CPIAUCSL: https://fred.stlouisfed.org/series/CPIAUCSL
- UNRATE: https://fred.stlouisfed.org/series/UNRATE
- FEDFUNDS: https://fred.stlouisfed.org/series/FEDFUNDS
- FRED API terms: https://fred.stlouisfed.org/docs/api/terms_of_use.html
- FRED service terms: https://fred.stlouisfed.org/legal/
- BLS copyright guidance: https://www.bls.gov/bls/linksite.htm
- Federal Reserve Board disclaimer: https://www.federalreserve.gov/disclaimer.htm

The export timestamp describes preparation of this dashboard file, not publication of the original economic data. Official source-publication time remains unknown.

Original acquisition response bundles, credentials and real SQLite databases remain excluded. No source organization endorses this project. The project MIT license does not license external datasets or trademarks.
