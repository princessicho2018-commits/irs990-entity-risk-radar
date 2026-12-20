"""ProPublica Nonprofit Explorer API v2 client for live IRS Form 990 vetting."""

import json
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

BASE_URL = "https://projects.propublica.org/nonprofits/api/v2"
USER_AGENT = "IRS990EntityRiskRadar/1.0 (https://github.com/princess-igwe-icho)"


def _fetch_json(url: str, timeout: int = 15) -> Dict[str, Any]:
    """Fetch and decode JSON from a ProPublica API endpoint."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_organizations(
    query: str,
    state: Optional[str] = None,
    limit: int = 15,
) -> List[Dict[str, Any]]:
    """Search ProPublica Nonprofit Explorer for organizations with extracted 990 data."""
    params: Dict[str, str] = {"q": query}
    if state:
        params["state[id]"] = state.upper()
    url = f"{BASE_URL}/search.json?{urllib.parse.urlencode(params)}"
    payload = _fetch_json(url)
    results = [
        org for org in payload.get("organizations", []) if org.get("have_extracts")
    ]
    return results[:limit]


def fetch_organization_detail(ein: int) -> Dict[str, Any]:
    """Fetch full organization metadata and multi-year filings_with_data by integer EIN."""
    url = f"{BASE_URL}/organizations/{int(ein)}.json"
    return _fetch_json(url)


def normalize_propublica_payload(
    payload: Dict[str, Any],
) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]]:
    """Convert a /organizations/:ein.json payload into (org, officers, numeric_facts).

    Returns None if no structured filings_with_data exist for the organization.
    """
    org_meta = payload.get("organization") or {}
    filings = sorted(
        payload.get("filings_with_data") or [],
        key=lambda f: int(f.get("tax_prd") or 0),
        reverse=True,
    )
    if not filings:
        return None

    latest = filings[0]
    prior = filings[1] if len(filings) > 1 else {}

    strein = org_meta.get("strein") or str(org_meta.get("ein", ""))
    street = (org_meta.get("address") or "").strip()
    city = (org_meta.get("city") or "").strip()
    state = (org_meta.get("state") or "").strip()
    zipcode = (org_meta.get("zipcode") or "").strip()
    full_address = ", ".join(part for part in [street, city, f"{state} {zipcode}".strip()] if part)

    total_revenue = float(latest.get("totrevenue") or 0.0)
    total_expenses = float(latest.get("totfuncexpns") or 0.0)
    prior_revenue = float(prior.get("totrevenue") or 0.0)
    officer_comp = float(latest.get("compnsatncurrofcr") or 0.0)
    pct_comp = latest.get("pct_compnsatncurrofcr")
    if officer_comp == 0.0 and pct_comp and total_expenses > 0:
        officer_comp = round(float(pct_comp) * total_expenses, 2)

    # Form 990 extracts don't always break out program_expenses vs admin_expenses;
    # use totfuncexpns fallback cleanly when functional breakdown is unavailable.
    program_expenses = float(
        latest.get("totprogsearn") or latest.get("totprgmrevnue") or total_expenses * 0.8
    )
    if total_expenses > 0 and program_expenses > total_expenses:
        program_expenses = total_expenses

    org_row: Dict[str, Any] = {
        "ein": strein,
        "name": org_meta.get("name") or f"EIN {strein}",
        "state": state or "US",
        "address": full_address or "UNKNOWN",
        "tax_year": int(latest.get("tax_prd_yr") or 0),
        "total_revenue": total_revenue,
        "total_expenses": total_expenses,
        "program_expenses": program_expenses,
        "admin_expenses": max(total_expenses - program_expenses, 0.0),
        "grants_paid": float(latest.get("grntstogovts") or 0.0),
        "employee_count": int(latest.get("noemplyeesw3cnt") or 1),
        "prior_year_revenue": prior_revenue,
    }

    officer_rows: List[Dict[str, Any]] = []
    if officer_comp > 0:
        officer_rows.append(
            {
                "ein": strein,
                "full_name": f"Aggregate Officer Comp ({strein})",
                "title": "Reported Officers/Directors",
                "compensation": officer_comp,
            }
        )

    # Extract multi-year financial line values for macro Benford/consistency checks
    tx_rows: List[Dict[str, Any]] = []
    financial_keys = [
        "totrevenue",
        "totfuncexpns",
        "totassetsend",
        "totliabend",
        "compnsatncurrofcr",
    ]
    for filing in filings:
        yr = filing.get("tax_prd_yr", "")
        for key in financial_keys:
            val = filing.get(key)
            if isinstance(val, (int, float)) and val > 0:
                tx_rows.append(
                    {
                        "ein": strein,
                        "counterparty_name": f"IRS990_{yr}_{key}",
                        "amount": float(val),
                        "category": "990 Extract Line",
                    }
                )

    return org_row, officer_rows, tx_rows


def fetch_live_dataset(
    query: Optional[str] = None,
    state: Optional[str] = None,
    eins: Optional[List[int]] = None,
    limit: int = 12,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Fetch and normalize live IRS 990 data from ProPublica Nonprofit Explorer API v2."""
    target_eins: List[int] = list(eins or [])
    if not target_eins:
        if not query:
            raise ValueError("Provide either query or eins for live ProPublica mode.")
        matches = search_organizations(query=query, state=state, limit=limit)
        target_eins = [int(m["ein"]) for m in matches if m.get("ein")]

    organizations: List[Dict[str, Any]] = []
    officers: List[Dict[str, Any]] = []
    transactions: List[Dict[str, Any]] = []

    for ein in target_eins:
        payload = fetch_organization_detail(ein)
        normalized = normalize_propublica_payload(payload)
        if not normalized:
            continue
        org_row, off_rows, tx_rows = normalized
        organizations.append(org_row)
        officers.extend(off_rows)
        transactions.extend(tx_rows)

    return organizations, officers, transactions
