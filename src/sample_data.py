"""Deterministic synthetic IRS 990-style dataset for demo and testing."""

import math
import random
from typing import Any, Dict, List, Tuple


def _benford_like_amounts(rng: random.Random, count: int, low: float, high: float) -> List[float]:
    """Generate log-uniform transaction amounts that naturally follow Benford's Law."""
    a = math.log(low)
    b = math.log(high)
    return [round(math.exp(rng.uniform(a, b)), 2) for _ in range(count)]


def _fabricated_amounts(rng: random.Random, count: int) -> List[float]:
    """Generate clustered amounts (e.g. $4,500-$4,999 / $8,000-$9,500) violating Benford's Law."""
    amounts: List[float] = []
    for _ in range(count):
        if rng.random() < 0.65:
            amounts.append(round(rng.uniform(4500.0, 4990.0), 2))  # threshold avoidance
        else:
            amounts.append(round(rng.uniform(8200.0, 9450.0), 2))
    return amounts


def generate_synthetic_dataset(seed: int = 42) -> Tuple[
    List[Dict[str, Any]],
    List[Dict[str, Any]],
    List[Dict[str, Any]],
]:
    """Return synthetic (organizations, officers, transactions) clearly labeled for testing."""
    rng = random.Random(seed)

    organizations: List[Dict[str, Any]] = [
        {
            "ein": "75-1000001",
            "name": "North Texas Literacy Alliance",
            "state": "TX",
            "address": "1200 Elm St, Dallas, TX 75202",
            "tax_year": 2025,
            "total_revenue": 1_850_000.0,
            "total_expenses": 1_720_000.0,
            "program_expenses": 1_460_000.0,
            "admin_expenses": 260_000.0,
            "grants_paid": 310_000.0,
            "employee_count": 18,
            "prior_year_revenue": 1_690_000.0,
        },
        {
            "ein": "75-1000002",
            "name": "Metroplex Youth STEM Fund",
            "state": "TX",
            "address": "450 Commerce St, Fort Worth, TX 76102",
            "tax_year": 2025,
            "total_revenue": 940_000.0,
            "total_expenses": 890_000.0,
            "program_expenses": 730_000.0,
            "admin_expenses": 160_000.0,
            "grants_paid": 420_000.0,
            "employee_count": 9,
            "prior_year_revenue": 875_000.0,
        },
        {
            "ein": "75-1000003",
            "name": "Gulf Coast Community Health Net",
            "state": "TX",
            "address": "810 Main St, Houston, TX 77002",
            "tax_year": 2025,
            "total_revenue": 3_400_000.0,
            "total_expenses": 3_150_000.0,
            "program_expenses": 2_650_000.0,
            "admin_expenses": 500_000.0,
            "grants_paid": 600_000.0,
            "employee_count": 32,
            "prior_year_revenue": 3_100_000.0,
        },
        {
            "ein": "75-1000004",
            "name": "Prairie Heritage Preservation",
            "state": "TX",
            "address": "305 Congress Ave, Austin, TX 78701",
            "tax_year": 2025,
            "total_revenue": 620_000.0,
            "total_expenses": 595_000.0,
            "program_expenses": 470_000.0,
            "admin_expenses": 125_000.0,
            "grants_paid": 95_000.0,
            "employee_count": 6,
            "prior_year_revenue": 580_000.0,
        },
        # High-risk shell / pass-through + shared ring + Benford anomaly
        {
            "ein": "88-9000101",
            "name": "Meridian Civic Impact Initiative",
            "state": "DE",
            "address": "990 Suite B Harbor Blvd, Wilmington, DE 19801",
            "tax_year": 2025,
            "total_revenue": 2_450_000.0,
            "total_expenses": 2_410_000.0,
            "program_expenses": 290_000.0,
            "admin_expenses": 2_120_000.0,
            "grants_paid": 240_000.0,
            "employee_count": 0,
            "prior_year_revenue": 180_000.0,
        },
        # Linked entity sharing address & officer + high comp ratio
        {
            "ein": "88-9000102",
            "name": "Harbor Global Relief Foundation",
            "state": "DE",
            "address": "990 Suite B Harbor Blvd, Wilmington, DE 19801",
            "tax_year": 2025,
            "total_revenue": 1_320_000.0,
            "total_expenses": 1_280_000.0,
            "program_expenses": 410_000.0,
            "admin_expenses": 870_000.0,
            "grants_paid": 300_000.0,
            "employee_count": 2,
            "prior_year_revenue": 310_000.0,
        },
        # Medium-risk threshold-structured disbursements + officer comp spike
        {
            "ein": "75-1000007",
            "name": "Red River Workforce Partners",
            "state": "TX",
            "address": "212 Lamar St, Plano, TX 75074",
            "tax_year": 2025,
            "total_revenue": 1_100_000.0,
            "total_expenses": 1_050_000.0,
            "program_expenses": 540_000.0,
            "admin_expenses": 510_000.0,
            "grants_paid": 120_000.0,
            "employee_count": 7,
            "prior_year_revenue": 950_000.0,
        },
    ]

    officers: List[Dict[str, Any]] = [
        {"ein": "75-1000001", "full_name": "Elena Martinez", "title": "Executive Director", "compensation": 125_000.0},
        {"ein": "75-1000002", "full_name": "Marcus Cole", "title": "President", "compensation": 98_000.0},
        {"ein": "75-1000003", "full_name": "Priya Nair", "title": "CEO", "compensation": 185_000.0},
        {"ein": "75-1000004", "full_name": "David Brooks", "title": "Director", "compensation": 72_000.0},
        {"ein": "88-9000101", "full_name": "Victor Sterling", "title": "Managing Director", "compensation": 1_240_000.0},
        {"ein": "88-9000102", "full_name": "Victor Sterling", "title": "Board Chair", "compensation": 610_000.0},
        {"ein": "75-1000007", "full_name": "Jordan Vance", "title": "Executive Director", "compensation": 495_000.0},
    ]

    transactions: List[Dict[str, Any]] = []
    benford_clean_eins = {"75-1000001", "75-1000002", "75-1000003", "75-1000004", "88-9000102"}
    for org in organizations:
        ein = org["ein"]
        if ein in benford_clean_eins:
            amounts = _benford_like_amounts(rng, 250, 100.0, 100_000.0)
            category = "Program Disbursement"
        else:
            amounts = _fabricated_amounts(rng, 250)
            category = "Consulting / Pass-Through"

        for idx, amt in enumerate(amounts, start=1):
            transactions.append(
                {
                    "ein": ein,
                    "counterparty_name": f"Vendor_{ein}_{idx:03d}",
                    "amount": amt,
                    "category": category,
                }
            )

    return organizations, officers, transactions
