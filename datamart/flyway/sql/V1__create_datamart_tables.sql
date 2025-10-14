CREATE TABLE IF NOT EXISTS dim_week (
    id              BIGSERIAL PRIMARY KEY,
    week_start      DATE NOT NULL,
    week_end        DATE NOT NULL,
    week_number     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_branch (
    id              BIGSERIAL PRIMARY KEY,
    branch_id       BIGINT NOT NULL
);

CREATE TABLE IF NOT EXISTS weekly_sales_fact (
    id              BIGSERIAL PRIMARY KEY,
    week_id         BIGINT NOT NULL,
    branch_id      BIGINT NOT NULL,
    total_deals     INTEGER NOT NULL,
    total_revenue   FLOAT NOT NULL
);
