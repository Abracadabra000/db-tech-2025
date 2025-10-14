from datetime import date, timedelta
from random import randint

from faker import Faker
from rich import print

from .config import load_db_config_from_env, get_seed_count
from .db import get_conn, exec_sql, fetch_all


fake = Faker()


def ensure_dim_week(conn):
    base_count = get_seed_count()
    existing = fetch_all(conn, "SELECT id FROM dim_week")
    to_add = max(0, base_count - len(existing))
    if to_add <= 0:
        return

    # Seed recent ISO weeks
    today = date.today()
    # Align to Monday of the current week
    monday = today - timedelta(days=today.weekday())
    for i in range(to_add):
        start = monday - timedelta(weeks=i)
        end = start + timedelta(days=6)
        week_number = int(start.strftime("%G%V"))  # ISO year+week, compact
        exec_sql(
            conn,
            "INSERT INTO dim_week(week_start, week_end, week_number) VALUES (%s, %s, %s)",
            (start, end, week_number),
        )


def ensure_dim_branch(conn):
    # Ensure exactly two branches exist with branch_id 1 and 2
    existing = fetch_all(conn, "SELECT branch_id FROM dim_branch")
    existing_ids = {r["branch_id"] for r in existing}
    for bid in (1, 2):
        if bid not in existing_ids:
            exec_sql(conn, "INSERT INTO dim_branch(branch_id) VALUES (%s)", (bid,))


def ensure_weekly_sales(conn):
    weeks = fetch_all(conn, "SELECT id FROM dim_week")
    # Restrict to the two canonical branches
    branches = fetch_all(conn, "SELECT id FROM dim_branch WHERE branch_id IN (1, 2) ORDER BY branch_id")
    if not weeks or not branches:
        return

    # For each branch-week pair, upsert one row
    for w in weeks:
        for b in branches:
            # Check existence
            exists = fetch_all(
                conn,
                "SELECT 1 FROM weekly_sales_fact WHERE week_id = %s AND branch_id = %s",
                (w["id"], b["id"]),
            )
            if exists:
                continue
            total_deals = randint(1, 50)
            # Simple revenue simulation: random average cheque 10-500
            avg_cheque = randint(10, 500)
            total_revenue = float(total_deals * avg_cheque)
            exec_sql(
                conn,
                "INSERT INTO weekly_sales_fact(week_id, branch_id, total_deals, total_revenue) VALUES (%s, %s, %s, %s)",
                (w["id"], b["id"], total_deals, total_revenue),
            )


def seed_current_db():
    from psycopg.errors import UndefinedTable

    with get_conn(load_db_config_from_env()) as conn:
        try:
            ensure_dim_week(conn)
            ensure_dim_branch(conn)
            ensure_weekly_sales(conn)
        except UndefinedTable:
            raise RuntimeError("Schema not found. Run Flyway migrations first.")


def main():
    print("[cyan]Seeding datamart DB...")
    seed_current_db()
    print("[green]Seeding complete")


if __name__ == "__main__":
    main()


