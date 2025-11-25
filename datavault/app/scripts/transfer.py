from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

from rich.console import Console
from rich.table import Table

from .config import (
    SourceDbConfig,
    TransferConfig,
    load_transfer_config_from_env,
)
from .db import exec_sql, fetch_all, fetch_one, get_conn


console = Console()

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass
class Watermark:
    timestamp: datetime
    last_id: int


@dataclass
class SyncResult:
    watermark: Watermark
    rows_processed: int = 0


@dataclass
class DimensionCache:
    customer: dict[str, int] = field(default_factory=dict)
    product: dict[str, int] = field(default_factory=dict)
    category: dict[str, int] = field(default_factory=dict)
    product_category_link: dict[str, int] = field(default_factory=dict)
    check: dict[str, int] = field(default_factory=dict)
    branch: dict[int, int] = field(default_factory=dict)
    date: dict[tuple[int, int, int, int, int, int], int] = field(default_factory=dict)


def get_watermark(conn, source_name: str, entity_name: str) -> Watermark:
    row = fetch_one(
        conn,
        """
        SELECT watermark, last_id
        FROM etl_watermark
        WHERE source_name = %s AND entity_name = %s
        """,
        (source_name, entity_name),
    )
    if not row:
        return Watermark(timestamp=EPOCH, last_id=0)
    ts = row["watermark"]
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return Watermark(timestamp=ts, last_id=int(row["last_id"]))


def _get_row_id(row: dict[str, Any]) -> int:
    if "row_id" in row:
        return int(row["row_id"])
    if "id" in row:
        return int(row["id"])
    raise KeyError("row must include 'row_id' or 'id'")


def set_watermark(conn, source_name: str, entity_name: str, value: Watermark) -> None:
    exec_sql(
        conn,
        """
        INSERT INTO etl_watermark(source_name, entity_name, watermark, last_id)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (source_name, entity_name)
        DO UPDATE SET watermark = EXCLUDED.watermark, last_id = EXCLUDED.last_id
        """,
        (source_name, entity_name, value.timestamp, value.last_id),
    )


def ensure_branch(conn, cache: DimensionCache, source: SourceDbConfig) -> int:
    if source.branch_key in cache.branch:
        return cache.branch[source.branch_key]

    row = fetch_one(
        conn,
        "INSERT INTO dim_branch(branch_key, rowguid) VALUES (%s, gen_random_uuid()) "
        "ON CONFLICT (branch_key) DO UPDATE SET branch_key = EXCLUDED.branch_key "
        "RETURNING id",
        (source.branch_key,),
    )
    branch_id = row["id"]
    cache.branch[source.branch_key] = branch_id
    return branch_id


def ensure_customer(conn, cache: DimensionCache, source: SourceDbConfig, row: dict[str, Any]) -> int:
    rowguid = str(row["rowguid"])
    customer_key = _get_row_id(row)
    params = (customer_key, row["name"], rowguid)
    result = fetch_one(
        conn,
        """
        INSERT INTO dim_customer(customer_key, customer_name, rowguid)
        VALUES (%s, %s, %s)
        ON CONFLICT (rowguid)
        DO UPDATE SET
            customer_key = EXCLUDED.customer_key,
            customer_name = EXCLUDED.customer_name
        RETURNING id
        """,
        params,
    )
    customer_id = result["id"]
    cache.customer[rowguid] = customer_id
    return customer_id


def ensure_category(conn, cache: DimensionCache, source: SourceDbConfig, row: dict[str, Any]) -> int:
    rowguid = str(row["rowguid"])
    category_key = _get_row_id(row)
    result = fetch_one(
        conn,
        """
        INSERT INTO dim_product_category(product_category_key, product_category_name, rowguid)
        VALUES (%s, %s, %s)
        ON CONFLICT (rowguid)
        DO UPDATE SET
            product_category_key = EXCLUDED.product_category_key,
            product_category_name = EXCLUDED.product_category_name
        RETURNING id
        """,
        (category_key, row["name"], rowguid),
    )
    category_id = result["id"]
    cache.category[rowguid] = category_id
    return category_id


def ensure_product(conn, cache: DimensionCache, source: SourceDbConfig, row: dict[str, Any]) -> int:
    rowguid = str(row["rowguid"])
    product_key = _get_row_id(row)
    result = fetch_one(
        conn,
        """
        INSERT INTO dim_product(product_key, product_name, rowguid)
        VALUES (%s, %s, %s)
        ON CONFLICT (rowguid)
        DO UPDATE SET
            product_key = EXCLUDED.product_key,
            product_name = EXCLUDED.product_name
        RETURNING id
        """,
        (product_key, row["name"], rowguid),
    )
    product_id = result["id"]
    cache.product[rowguid] = product_id
    return product_id


def ensure_product_category_link(
    conn,
    cache: DimensionCache,
    link_rowguid: str,
    product_id: int,
    category_id: int,
) -> int:
    result = fetch_one(
        conn,
        """
        INSERT INTO dim_product_category_link(product_category_link_key, product_key, product_category_key, rowguid)
        VALUES (DEFAULT, %s, %s, %s)
        ON CONFLICT (rowguid)
        DO UPDATE SET
            product_key = EXCLUDED.product_key,
            product_category_key = EXCLUDED.product_category_key
        RETURNING id
        """,
        (product_id, category_id, link_rowguid),
    )
    link_id = result["id"]
    cache.product_category_link[link_rowguid] = link_id
    return link_id


def ensure_check(conn, cache: DimensionCache, source: SourceDbConfig, deal_row: dict[str, Any]) -> int:
    rowguid = str(deal_row["deal_rowguid"])
    if rowguid in cache.check:
        return cache.check[rowguid]

    check_key = int(deal_row["deal_id"])
    result = fetch_one(
        conn,
        """
        INSERT INTO dim_check(check_key, rowguid)
        VALUES (%s, %s)
        ON CONFLICT (rowguid)
        DO UPDATE SET check_key = EXCLUDED.check_key
        RETURNING id
        """,
        (check_key, rowguid),
    )
    check_id = result["id"]
    cache.check[rowguid] = check_id
    return check_id


def ensure_date(conn, cache: DimensionCache, dt: datetime) -> int:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    key = (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
    if key in cache.date:
        return cache.date[key]

    result = fetch_one(
        conn,
        """
        INSERT INTO dim_date(year, month, day, hour, minute, second)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (year, month, day, hour, minute, second)
        DO UPDATE SET year = EXCLUDED.year
        RETURNING id
        """,
        key,
    )
    date_id = result["id"]
    cache.date[key] = date_id
    return date_id


def iter_modified_rows(
    source_conn,
    query: str,
    watermark: Watermark,
    batch_size: int,
) -> Iterable[list[dict[str, Any]]]:
    current = Watermark(timestamp=watermark.timestamp, last_id=watermark.last_id)
    while True:
        rows = fetch_all(
            source_conn,
            query,
            (current.timestamp, current.timestamp, current.last_id, batch_size),
        )
        if not rows:
            break
        yield rows
        last_row = rows[-1]
        current = Watermark(
            timestamp=last_row["modified_date"],
            last_id=int(last_row["row_id"]),
        )


def sync_customers(
    source_cfg: SourceDbConfig,
    source_conn,
    target_conn,
    cache: DimensionCache,
    batch_size: int,
) -> SyncResult:
    watermark = get_watermark(target_conn, source_cfg.name, "customer")
    query = """
        SELECT id AS row_id, name, rowguid, modified_date
        FROM customer
        WHERE (modified_date > %s) OR (modified_date = %s AND id > %s)
        ORDER BY modified_date, id
        LIMIT %s
    """
    latest = watermark
    processed_rows = 0
    for batch in iter_modified_rows(source_conn, query, watermark, batch_size):
        processed_rows += len(batch)
        for row in batch:
            ensure_customer(target_conn, cache, source_cfg, row)
        last = batch[-1]
        latest = Watermark(last["modified_date"], int(last["row_id"]))
        set_watermark(target_conn, source_cfg.name, "customer", latest)
    return SyncResult(watermark=latest, rows_processed=processed_rows)


def sync_categories(
    source_cfg: SourceDbConfig,
    source_conn,
    target_conn,
    cache: DimensionCache,
    batch_size: int,
) -> SyncResult:
    watermark = get_watermark(target_conn, source_cfg.name, "category")
    query = """
        SELECT id AS row_id, name, rowguid, modified_date
        FROM category
        WHERE (modified_date > %s) OR (modified_date = %s AND id > %s)
        ORDER BY modified_date, id
        LIMIT %s
    """
    processed_rows = 0
    for batch in iter_modified_rows(source_conn, query, watermark, batch_size):
        processed_rows += len(batch)
        for row in batch:
            ensure_category(target_conn, cache, source_cfg, row)
        last = batch[-1]
        watermark = Watermark(last["modified_date"], int(last["row_id"]))
        set_watermark(target_conn, source_cfg.name, "category", watermark)
    return SyncResult(watermark=watermark, rows_processed=processed_rows)


def sync_products(
    source_cfg: SourceDbConfig,
    source_conn,
    target_conn,
    cache: DimensionCache,
    batch_size: int,
) -> SyncResult:
    watermark = get_watermark(target_conn, source_cfg.name, "product")
    query = """
        SELECT id AS row_id, name, catalog_price, rowguid, modified_date
        FROM product
        WHERE (modified_date > %s) OR (modified_date = %s AND id > %s)
        ORDER BY modified_date, id
        LIMIT %s
    """
    processed_rows = 0
    for batch in iter_modified_rows(source_conn, query, watermark, batch_size):
        processed_rows += len(batch)
        for row in batch:
            ensure_product(target_conn, cache, source_cfg, row)
        last = batch[-1]
        watermark = Watermark(last["modified_date"], int(last["row_id"]))
        set_watermark(target_conn, source_cfg.name, "product", watermark)
    return SyncResult(watermark=watermark, rows_processed=processed_rows)


def sync_product_links(
    source_cfg: SourceDbConfig,
    source_conn,
    target_conn,
    cache: DimensionCache,
    batch_size: int,
) -> SyncResult:
    watermark = get_watermark(target_conn, source_cfg.name, "product_category")
    query = """
        SELECT
            pc.id AS row_id,
            pc.rowguid AS link_rowguid,
            pc.modified_date,
            p.rowguid AS product_rowguid,
            c.rowguid AS category_rowguid
        FROM product_category pc
        JOIN product p ON p.id = pc.product_id
        JOIN category c ON c.id = pc.category_id
        WHERE (pc.modified_date > %s) OR (pc.modified_date = %s AND pc.id > %s)
        ORDER BY pc.modified_date, pc.id
        LIMIT %s
    """
    processed_rows = 0
    for batch in iter_modified_rows(source_conn, query, watermark, batch_size):
        processed_rows += len(batch)
        for row in batch:
            product_rowguid = str(row["product_rowguid"])
            category_rowguid = str(row["category_rowguid"])

            product_id = cache.product.get(product_rowguid)
            if not product_id:
                prod_row = fetch_one(
                    source_conn,
                    "SELECT id, name, catalog_price, rowguid FROM product WHERE rowguid = %s",
                    (product_rowguid,),
                )
                product_id = ensure_product(target_conn, cache, source_cfg, prod_row)
            category_id = cache.category.get(category_rowguid)
            if not category_id:
                cat_row = fetch_one(
                    source_conn,
                    "SELECT id, name, rowguid FROM category WHERE rowguid = %s",
                    (category_rowguid,),
                )
                category_id = ensure_category(target_conn, cache, source_cfg, cat_row)
            ensure_product_category_link(
                target_conn,
                cache,
                str(row["link_rowguid"]),
                product_id,
                category_id,
            )
        last = batch[-1]
        watermark = Watermark(last["modified_date"], int(last["row_id"]))
        set_watermark(target_conn, source_cfg.name, "product_category", watermark)
    return SyncResult(watermark=watermark, rows_processed=processed_rows)


def sync_deal_items(
    source_cfg: SourceDbConfig,
    source_conn,
    target_conn,
    cache: DimensionCache,
    branch_id: int,
    batch_size: int,
) -> SyncResult:
    watermark = get_watermark(target_conn, source_cfg.name, "deal_item")
    query = """
        SELECT
            di.id AS row_id,
            di.rowguid AS item_rowguid,
            di.modified_date,
            di.price,
            di.quantity,
            d.id AS deal_id,
            d.rowguid AS deal_rowguid,
            d.deal_date,
            d.customer_id,
            c.rowguid AS customer_rowguid,
            di.product_id,
            p.rowguid AS product_rowguid
        FROM deal_item di
        JOIN deal d ON d.id = di.deal_id
        JOIN customer c ON c.id = d.customer_id
        JOIN product p ON p.id = di.product_id
        WHERE (di.modified_date > %s) OR (di.modified_date = %s AND di.id > %s)
        ORDER BY di.modified_date, di.id
        LIMIT %s
    """
    processed_rows = 0
    for batch in iter_modified_rows(source_conn, query, watermark, batch_size):
        processed_rows += len(batch)
        for row in batch:
            customer_rowguid = str(row["customer_rowguid"])
            product_rowguid = str(row["product_rowguid"])

            customer_dim_id = cache.customer.get(customer_rowguid)
            if not customer_dim_id:
                cust_row = fetch_one(
                    source_conn,
                    "SELECT id, name, rowguid FROM customer WHERE rowguid = %s",
                    (customer_rowguid,),
                )
                customer_dim_id = ensure_customer(target_conn, cache, source_cfg, cust_row)

            product_dim_id = cache.product.get(product_rowguid)
            if not product_dim_id:
                prod_row = fetch_one(
                    source_conn,
                    "SELECT id, name, catalog_price, rowguid FROM product WHERE rowguid = %s",
                    (product_rowguid,),
                )
                product_dim_id = ensure_product(target_conn, cache, source_cfg, prod_row)

            date_dim_id = ensure_date(target_conn, cache, row["deal_date"])
            check_dim_id = ensure_check(target_conn, cache, source_cfg, row)

            fetch_one(
                target_conn,
                """
                INSERT INTO deal_fact(
                    check_key,
                    customer_key,
                    date_key,
                    price,
                    quantity,
                    product_key,
                    branch_key,
                    rowguid
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (rowguid)
                DO UPDATE SET
                    price = EXCLUDED.price,
                    quantity = EXCLUDED.quantity,
                    product_key = EXCLUDED.product_key,
                    date_key = EXCLUDED.date_key,
                    customer_key = EXCLUDED.customer_key,
                    branch_key = EXCLUDED.branch_key,
                    check_key = EXCLUDED.check_key
                RETURNING id
                """,
                (
                    check_dim_id,
                    customer_dim_id,
                    date_dim_id,
                    row["price"],
                    row["quantity"],
                    product_dim_id,
                    branch_id,
                    str(row["item_rowguid"]),
                ),
            )
        last = batch[-1]
        watermark = Watermark(last["modified_date"], int(last["row_id"]))
        set_watermark(target_conn, source_cfg.name, "deal_item", watermark)
    return SyncResult(watermark=watermark, rows_processed=processed_rows)


def process_source(
    cfg: TransferConfig,
    source_cfg: SourceDbConfig,
    cache: DimensionCache,
) -> bool:
    console.log(f"Processing source '{source_cfg.name}'")
    with get_conn(cfg.target) as target_conn, get_conn(source_cfg) as source_conn:
        branch_id = ensure_branch(target_conn, cache, source_cfg)

        before_snapshot = {
            "customer": get_watermark(target_conn, source_cfg.name, "customer"),
            "category": get_watermark(target_conn, source_cfg.name, "category"),
            "product": get_watermark(target_conn, source_cfg.name, "product"),
            "product_category": get_watermark(target_conn, source_cfg.name, "product_category"),
            "deal_item": get_watermark(target_conn, source_cfg.name, "deal_item"),
        }

        results = {
            "customer": sync_customers(source_cfg, source_conn, target_conn, cache, cfg.batch_size),
            "category": sync_categories(source_cfg, source_conn, target_conn, cache, cfg.batch_size),
            "product": sync_products(source_cfg, source_conn, target_conn, cache, cfg.batch_size),
            "product_category": sync_product_links(source_cfg, source_conn, target_conn, cache, cfg.batch_size),
            "deal_item": sync_deal_items(
                source_cfg,
                source_conn,
                target_conn,
                cache,
                branch_id,
                cfg.batch_size,
            ),
        }

        after_snapshot = {name: result.watermark for name, result in results.items()}

        changes = [
            name
            for name, before in before_snapshot.items()
            if after_snapshot[name].timestamp > before.timestamp
            or after_snapshot[name].last_id > before.last_id
        ]
        activity_table = Table("Entity", "Rows processed")
        total_rows = 0
        for name, result in results.items():
            total_rows += result.rows_processed
            activity_table.add_row(name, str(result.rows_processed))
        console.print(activity_table)

        if changes:
            table = Table("Entity", "Watermark")
            for name in changes:
                wm = after_snapshot[name]
                table.add_row(name, f"{wm.timestamp.isoformat()} / {wm.last_id}")
            console.print(table)
            return True
        console.log(
            f"No changes detected for '{source_cfg.name}' in this cycle"
            if total_rows == 0
            else f"Processed {total_rows} rows for '{source_cfg.name}' with no watermark updates"
        )

    return False


def run_service() -> None:
    cfg = load_transfer_config_from_env()
    cache = DimensionCache()

    console.log("Starting transfer service")
    console.log(
        f"Sources: {[s.name for s in cfg.sources]} | poll={cfg.poll_interval.total_seconds():.0f}s"
    )
    while True:
        any_changes = False
        for source_cfg in cfg.sources:
            try:
                processed = process_source(cfg, source_cfg, cache)
                any_changes = any_changes or processed
            except Exception as exc:  # pragma: no cover - defensive logging
                console.print(f"[red]Failed to process source {source_cfg.name}: {exc!r}")
        if cfg.run_once:
            break
        sleep_for = cfg.poll_interval.total_seconds()
        if not any_changes:
            time.sleep(sleep_for)


if __name__ == "__main__":
    run_service()

