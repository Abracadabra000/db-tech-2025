CREATE TABLE IF NOT EXISTS etl_watermark (
    source_name TEXT NOT NULL,
    entity_name TEXT NOT NULL,
    watermark   TIMESTAMPTZ NOT NULL,
    last_id     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (source_name, entity_name)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_customer_rowguid
    ON dim_customer(rowguid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_product_rowguid
    ON dim_product(rowguid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_product_category_rowguid
    ON dim_product_category(rowguid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_product_category_link_rowguid
    ON dim_product_category_link(rowguid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_check_rowguid
    ON dim_check(rowguid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_deal_fact_rowguid
    ON deal_fact(rowguid);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_branch_branch_key
    ON dim_branch(branch_key);

CREATE UNIQUE INDEX IF NOT EXISTS uq_dim_date_components
    ON dim_date(year, month, day, hour, minute, second);

