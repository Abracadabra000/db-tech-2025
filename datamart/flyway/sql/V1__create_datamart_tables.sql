CREATE TABLE IF NOT EXISTS dim_week (
    id              BIGSERIAL PRIMARY KEY,
    week_start      DATE NOT NULL,
    week_end        DATE NOT NULL,
    week_number     INTEGER NOT NULL,
    rowguid         UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_branch (
    id              BIGSERIAL PRIMARY KEY,
    branch_id       BIGINT NOT NULL,
    rowguid         UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS weekly_sales_fact (
    id              BIGSERIAL PRIMARY KEY,
    week_id         BIGINT NOT NULL,
    branch_id      BIGINT NOT NULL,
    total_deals     INTEGER NOT NULL,
    total_revenue   FLOAT NOT NULL,
    date_modified   TIMESTAMPTZ NOT NULL DEFAULT now(),
    rowguid         UUID NOT NULL DEFAULT gen_random_uuid()
);
