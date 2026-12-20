"""ACFE-aligned fraud, financial anomaly, and entity-link detectors."""

import math
import statistics
from typing import Any, Dict, List, Optional, Tuple

BENFORD_EXPECTED: Dict[int, float] = {
    d: math.log10(1.0 + 1.0 / d) for d in range(1, 10)
}


def extract_leading_digit(amount: float) -> Optional[int]:
    """Return the first nonzero decimal digit (1-9) of a positive number."""
    if amount <= 0 or math.isnan(amount) or math.isinf(amount):
        return None
    for ch in f"{amount:.10e}":
        if "1" <= ch <= "9":
            return int(ch)
    return None


def benford_first_digit_test(amounts: List[float]) -> Dict[str, Any]:
    """Compute Benford's Law Mean Absolute Deviation (MAD) and chi-square.

    Uses Nigrini MAD conformity thresholds for first-digit testing:
      < 0.006: Close conformity
      < 0.012: Acceptable conformity
      < 0.015: Marginally acceptable conformity
      >= 0.015: Nonconformity (elevated manipulation/fabrication risk)
    """
    digits = [d for d in (extract_leading_digit(a) for a in amounts) if d is not None]
    n = len(digits)
    if n < 30:
        return {
            "sample_size": n,
            "mad": None,
            "chi_square": None,
            "conformity": "Insufficient sample (n < 30)",
            "flagged": False,
        }

    counts = {d: 0 for d in range(1, 10)}
    for d in digits:
        counts[d] += 1

    abs_devs: List[float] = []
    chi_square = 0.0
    for d in range(1, 10):
        observed_prop = counts[d] / n
        expected_prop = BENFORD_EXPECTED[d]
        expected_count = expected_prop * n
        abs_devs.append(abs(observed_prop - expected_prop))
        chi_square += ((counts[d] - expected_count) ** 2) / expected_count

    mad = sum(abs_devs) / 9.0
    if mad < 0.006:
        conformity = "Close conformity"
    elif mad < 0.012:
        conformity = "Acceptable conformity"
    elif mad < 0.015:
        conformity = "Marginally acceptable"
    else:
        conformity = "Nonconformity"

    return {
        "sample_size": n,
        "mad": round(mad, 5),
        "chi_square": round(chi_square, 2),
        "conformity": conformity,
        "flagged": mad >= 0.015 and chi_square >= 15.51,  # p < 0.05 at df=8
    }


def compute_peer_comp_stats(orgs: List[Dict[str, Any]]) -> Tuple[float, float]:
    """Compute mean and population stdev of officer compensation ratio."""
    ratios = [
        o["total_officer_comp"] / o["total_expenses"]
        for o in orgs
        if o["total_expenses"] > 0
    ]
    if len(ratios) < 2:
        return (ratios[0] if ratios else 0.0, 0.0)
    return (statistics.mean(ratios), statistics.pstdev(ratios))


def score_organization(
    org: Dict[str, Any],
    benford_result: Dict[str, Any],
    shared_address_eins: set,
    shared_officer_eins: set,
    peer_comp_mean: float,
    peer_comp_stdev: float,
) -> Dict[str, Any]:
    """Score a single organization across pass-through, compensation, link, and Benford signals."""
    score = 0
    flags: List[str] = []

    rev = float(org["total_revenue"])
    exp = float(org["total_expenses"])
    prog = float(org["program_expenses"])
    prior_rev = float(org["prior_year_revenue"])
    emp = int(org["employee_count"])
    comp = float(org["total_officer_comp"])

    program_ratio = (prog / exp) if exp > 0 else 0.0
    comp_ratio = (comp / exp) if exp > 0 else 0.0
    yoy_growth = ((rev - prior_rev) / prior_rev) if prior_rev > 0 else 0.0

    # 1. Pass-through / Shell profile: high revenue with minimal staff & low program spend
    if rev >= 500_000 and emp == 0 and program_ratio < 0.25:
        score += 30
        flags.append(
            f"Shell/pass-through profile: ${rev:,.0f} revenue, 0 employees, "
            f"{program_ratio:.1%} program ratio"
        )
    elif exp > 0 and program_ratio < 0.40:
        score += 15
        flags.append(f"Low program expense ratio ({program_ratio:.1%})")

    # 2. Rapid unexplained revenue spike
    if prior_rev > 0 and yoy_growth >= 2.0 and rev >= 250_000:
        score += 15
        flags.append(f"Extreme YoY revenue spike (+{yoy_growth:.0%})")

    # 3. Executive compensation outlier (peer z-score + absolute share)
    comp_z = (
        (comp_ratio - peer_comp_mean) / peer_comp_stdev
        if peer_comp_stdev > 0
        else 0.0
    )
    if comp_ratio >= 0.45 or comp_z >= 2.0:
        score += 20
        flags.append(
            f"Officer compensation outlier ({comp_ratio:.1%} of expenses, z={comp_z:.2f})"
        )

    # 4. Shared registered address or overlapping officer ring
    if org["ein"] in shared_address_eins:
        score += 15
        flags.append("Shared physical address across multiple EINs")
    if org["ein"] in shared_officer_eins:
        score += 15
        flags.append("Overlapping officer across multiple EINs")

    # 5. Benford's Law nonconformity on disbursement transactions
    if benford_result.get("flagged"):
        score += 20
        flags.append(
            f"Benford 1st-digit nonconformity (MAD={benford_result['mad']}, "
            f"chi2={benford_result['chi_square']})"
        )

    bounded_score = min(score, 100)
    if bounded_score >= 60:
        tier = "HIGH"
    elif bounded_score >= 30:
        tier = "MEDIUM"
    else:
        tier = "LOW"

    return {
        "ein": org["ein"],
        "name": org["name"],
        "state": org["state"],
        "tax_year": org["tax_year"],
        "total_revenue": rev,
        "program_ratio": round(program_ratio, 4),
        "officer_comp_ratio": round(comp_ratio, 4),
        "benford_mad": benford_result.get("mad"),
        "risk_score": bounded_score,
        "risk_tier": tier,
        "flags": flags,
    }
