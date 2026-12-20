"""End-to-end investigative pipeline: load filings -> SQL link queries -> risk report."""

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from src.db import (
    init_db,
    load_records,
    query_org_financial_summary,
    query_shared_addresses,
    query_shared_officers,
    query_transactions_by_ein,
)
from src.detectors import (
    benford_first_digit_test,
    compute_peer_comp_stats,
    score_organization,
)
from src.propublica_client import fetch_live_dataset
from src.sample_data import generate_synthetic_dataset


def _extract_flagged_eins(rows: List[Dict[str, Any]]) -> Set[str]:
    """Extract EIN prefixes from SQL GROUP_CONCAT entity strings."""
    eins: Set[str] = set()
    for row in rows:
        for item in row["entities"].split("; "):
            ein = item.split(" (", 1)[0].strip()
            if ein:
                eins.add(ein)
    return eins


def run_pipeline(
    project_dir: Path,
    mode: str = "demo",
    query: Optional[str] = None,
    state: Optional[str] = None,
    eins: Optional[List[int]] = None,
    limit: int = 12,
) -> Dict[str, Any]:
    """Execute SQL + Python fraud risk pipeline and write Markdown, JSON, and CSV outputs."""
    db_path = project_dir / "data" / "filings.db"
    reports_dir = project_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    if mode == "live":
        orgs, officers, transactions = fetch_live_dataset(
            query=query, state=state, eins=eins, limit=limit
        )
    else:
        orgs, officers, transactions = generate_synthetic_dataset(seed=42)

    conn = init_db(db_path)
    try:
        load_records(conn, orgs, officers, transactions)
        org_summaries = query_org_financial_summary(conn)
        shared_addresses = query_shared_addresses(conn)
        shared_officers = query_shared_officers(conn)

        shared_addr_eins = _extract_flagged_eins(shared_addresses)
        shared_off_eins = _extract_flagged_eins(shared_officers)
        peer_mean, peer_stdev = compute_peer_comp_stats(org_summaries)

        scored: List[Dict[str, Any]] = []
        for org in org_summaries:
            tx_amounts = query_transactions_by_ein(conn, org["ein"])
            benford = benford_first_digit_test(tx_amounts)
            scored.append(
                score_organization(
                    org=org,
                    benford_result=benford,
                    shared_address_eins=shared_addr_eins,
                    shared_officer_eins=shared_off_eins,
                    peer_comp_mean=peer_mean,
                    peer_comp_stdev=peer_stdev,
                )
            )
    finally:
        conn.close()

    scored.sort(key=lambda r: r["risk_score"], reverse=True)

    json_path = reports_dir / "flagged_entities.json"
    json_path.write_text(
        json.dumps(
            {
                "mode": mode,
                "scored_entities": scored,
                "shared_addresses": shared_addresses,
                "shared_officers": shared_officers,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    csv_path = reports_dir / "flagged_entities.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "ein",
                "name",
                "state",
                "tax_year",
                "total_revenue",
                "program_ratio",
                "officer_comp_ratio",
                "benford_mad",
                "risk_score",
                "risk_tier",
                "flags",
            ],
        )
        writer.writeheader()
        for row in scored:
            csv_row = dict(row)
            csv_row["flags"] = " | ".join(row["flags"])
            writer.writerow(csv_row)

    md_lines = [
        f"# IRS 990 & Entity Fraud Risk Triage Report ({mode.upper()} mode)",
        "",
        f"Entities evaluated: **{len(scored)}** | "
        f"Shared-address clusters: **{len(shared_addresses)}** | "
        f"Cross-entity officer links: **{len(shared_officers)}**",
        "",
        "| EIN | Organization | Score | Tier | Program % | Officer Comp % | Benford MAD | Primary Red Flags |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for row in scored:
        flags_str = "; ".join(row["flags"]) if row["flags"] else "None"
        mad_str = str(row["benford_mad"]) if row["benford_mad"] is not None else "N/A"
        md_lines.append(
            f"| {row['ein']} | {row['name']} | {row['risk_score']} | {row['risk_tier']} | "
            f"{row['program_ratio']:.1%} | {row['officer_comp_ratio']:.1%} | {mad_str} | {flags_str} |"
        )

    md_lines.extend(["", "## Entity-Resolution Link Findings", ""])
    if not shared_addresses and not shared_officers:
        md_lines.append("- No shared physical addresses or overlapping officers detected in this batch.")
    for addr in shared_addresses:
        md_lines.append(
            f"- **Shared Address (`{addr['normalized_address']}`):** {addr['entities']}"
        )
    for off in shared_officers:
        md_lines.append(
            f"- **Shared Officer (`{off['normalized_officer']}`, "
            f"Combined Comp ${off['combined_compensation']:,.0f}):** {off['entities']}"
        )

    report_path = reports_dir / "risk_report.md"
    report_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {
        "mode": mode,
        "scored_entities": scored,
        "shared_addresses": shared_addresses,
        "shared_officers": shared_officers,
        "report_path": str(report_path),
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="IRS 990 & Entity Fraud Risk Radar")
    parser.add_argument("--mode", choices=["demo", "live"], default="demo")
    parser.add_argument("--query", default=None, help="Search query for live ProPublica mode")
    parser.add_argument("--state", default=None, help="Two-letter US state filter for live mode")
    parser.add_argument("--eins", default=None, help="Comma-separated integer EINs for live mode")
    parser.add_argument("--limit", type=int, default=12, help="Max search results in live mode")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    ein_list = (
        [int(x.strip().replace("-", "")) for x in args.eins.split(",") if x.strip()]
        if args.eins
        else None
    )
    summary = run_pipeline(
        Path(__file__).resolve().parent.parent,
        mode=args.mode,
        query=args.query,
        state=args.state,
        eins=ein_list,
        limit=args.limit,
    )
    print(f"Wrote triage report to {summary['report_path']}")
    for entity in summary["scored_entities"]:
        print(
            f"[{entity['risk_tier']:6s}] {entity['risk_score']:3d}/100 | "
            f"{entity['ein']} {entity['name']} -> {len(entity['flags'])} flags"
        )
