# IRS 990 & Entity Fraud Risk Radar

An ACFE-aligned investigative analytics pipeline built with **Python** and **SQLite (SQL)** to triage nonprofit / grant-recipient filings for shell-entity behavior, cross-entity officer networks, executive compensation anomalies, and structured disbursement fraud.

## Why This Project Exists
Inspired by real-world grant & foundation due diligence against IRS Form 990 and ProPublica filings, this pipeline translates **Certified Fraud Examiner (CFE)** forensic methodology into reproducible SQL and Python checks used in **AML, Threat Finance, Procurement Fraud, and Intelligence Analysis**.

## Detection Modules
1. **Live ProPublica Nonprofit Explorer API v2 Ingestion (`src/propublica_client.py`):**
   - Pulls live IRS Form 990 / 990-EZ / 990-PF extracts by keyword, state, or EIN (`search.json` and `organizations/:ein.json`) and normalizes multi-year financials into SQLite.
2. **SQL Entity-Resolution & Ring Detection (`src/db.py`):**
   - Identifies distinct EINs sharing normalized physical addresses (`GROUP BY` + `HAVING COUNT(DISTINCT ein) > 1`).
   - Detects overlapping officers/board chairs across multiple organizations and aggregates combined compensation.
3. **Benford's Law First-Digit Forensic Test (`src/detectors.py`):**
   - Evaluates disbursement line items against theoretical Benford frequencies using **Nigrini Mean Absolute Deviation (MAD)** thresholds and **chi-square** significance (`df = 8, p < 0.05`).
   - Catches threshold-avoidance / structuring patterns (e.g., clustered disbursements just under `$5,000` or `$10,000`).
4. **Pass-Through & Compensation Outlier Scoring (`src/detectors.py`):**
   - Flags low program-spend / zero-employee high-revenue profiles and extreme YoY revenue spikes.
   - Computes peer z-scores on executive compensation as a share of total expenses.

## Project Structure
```text
irs990-entity-risk-radar/
├── src/
│   ├── db.py                 # SQLite schema & SQL entity-link / financial queries
│   ├── detectors.py          # Benford's Law, z-score outlier, and risk-tier scoring
│   ├── propublica_client.py  # Live ProPublica Nonprofit Explorer API v2 client
│   ├── sample_data.py        # Synthetic IRS 990-style demo dataset (clean + anomalies)
│   └── pipeline.py           # CLI runner (--mode demo | live) exporting MD/JSON/CSV
├── tests/
│   └── test_detectors.py
└── reports/                  # Generated triage reports
```

## Quick Start
```bash
# Run unit & integration tests
python3 -m unittest discover -s tests -v

# Run synthetic demo triage report
python3 -m src.pipeline --mode demo

# Run live ProPublica IRS 990 search (requires internet access)
python3 -m src.pipeline --mode live --query "foundation" --state TX --limit 15

# Vet specific EINs directly
python3 -m src.pipeline --mode live --eins 751234567,881234567
```
