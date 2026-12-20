"""SQLite storage and SQL investigative queries for IRS 990 entity filings."""

from pathlib import Path
import sqlite3
from typing import Any, Dict, List

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS organizations (
    ein TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    address TEXT NOT NULL,
    tax_year INTEGER NOT NULL,
    total_revenue REAL NOT NULL,
    total_expenses REAL NOT NULL,
    program_expenses REAL NOT NULL,
    admin_expenses REAL NOT NULL,
    grants_paid REAL NOT NULL,
    employee_count INTEGER NOT NULL,
    prior_year_revenue REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS officers (
    officer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ein TEXT NOT NULL,
    full_name TEXT NOT NULL,
    title TEXT NOT NULL,
    compensation REAL NOT NULL,
    FOREIGN KEY (ein) REFERENCES organizations(ein) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS transactions (
    tx_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ein TEXT NOT NULL,
    counterparty_name TEXT NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    FOREIGN KEY (ein) REFERENCES organizations(ein) ON DELETE CASCADE
);
"""


def init_db(db_path: Path) -> sqlite3.Connection:
    """Create database tables cleanly and return an open connection."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    return conn


def load_records(
    conn: sqlite3.Connection,
    organizations: List[Dict[str, Any]],
    officers: List[Dict[str, Any]],
    transactions: List[Dict[str, Any]],
) -> None:
    """Insert organizations, officers, and financial line items in one transaction."""
    with conn:
        conn.executemany(
            """
            INSERT INTO organizations (
                ein, name, state, address, tax_year, total_revenue,
                total_expenses, program_expenses, admin_expenses,
                grants_paid, employee_count, prior_year_revenue
            ) VALUES (
                :ein, :name, :state, :address, :tax_year, :total_revenue,
                :total_expenses, :program_expenses, :admin_expenses,
                :grants_paid, :employee_count, :prior_year_revenue
            )
            """,
            organizations,
        )
        conn.executemany(
            """
            INSERT INTO officers (ein, full_name, title, compensation)
            VALUES (:ein, :full_name, :title, :compensation)
            """,
            officers,
        )
        conn.executemany(
            """
            INSERT INTO transactions (ein, counterparty_name, amount, category)
            VALUES (:ein, :counterparty_name, :amount, :category)
            """,
            transactions,
        )


def query_shared_addresses(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Return addresses shared by two or more distinct EINs."""
    rows = conn.execute(
        """
        SELECT
            UPPER(TRIM(address)) AS normalized_address,
            COUNT(DISTINCT ein) AS entity_count,
            GROUP_CONCAT(ein || ' (' || name || ')', '; ') AS entities
        FROM organizations
        GROUP BY UPPER(TRIM(address))
        HAVING COUNT(DISTINCT ein) > 1
        ORDER BY entity_count DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def query_shared_officers(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Return individuals serving as officers across multiple distinct EINs."""
    rows = conn.execute(
        """
        SELECT
            UPPER(TRIM(o.full_name)) AS normalized_officer,
            COUNT(DISTINCT o.ein) AS entity_count,
            SUM(o.compensation) AS combined_compensation,
            GROUP_CONCAT(o.ein || ' (' || org.name || ')', '; ') AS entities
        FROM officers o
        JOIN organizations org ON org.ein = o.ein
        GROUP BY UPPER(TRIM(o.full_name))
        HAVING COUNT(DISTINCT o.ein) > 1
        ORDER BY entity_count DESC, combined_compensation DESC
        """
    ).fetchall()
    return [dict(r) for r in rows]


def query_org_financial_summary(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Join organizations with aggregate officer compensation using SQL."""
    rows = conn.execute(
        """
        SELECT
            org.*,
            COALESCE(SUM(o.compensation), 0.0) AS total_officer_comp
        FROM organizations org
        LEFT JOIN officers o ON o.ein = org.ein
        GROUP BY org.ein
        ORDER BY org.ein
        """
    ).fetchall()
    return [dict(r) for r in rows]


def query_transactions_by_ein(conn: sqlite3.Connection, ein: str) -> List[float]:
    """Fetch positive transaction amounts for Benford's Law testing."""
    rows = conn.execute(
        "SELECT amount FROM transactions WHERE ein = ? AND amount > 0",
        (ein,),
    ).fetchall()
    return [float(r["amount"]) for r in rows]
