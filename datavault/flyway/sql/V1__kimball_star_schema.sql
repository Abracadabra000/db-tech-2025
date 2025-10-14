CREATE TABLE IF NOT EXISTS dim_customer (
    id               SERIAL PRIMARY KEY,
    customer_key     INTEGER,
    customer_name    TEXT NOT NULL,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_product (
    id               SERIAL PRIMARY KEY,
    product_key      INTEGER,
    product_name     TEXT NOT NULL,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_branch (
    id               SERIAL PRIMARY KEY,
    branch_key       INTEGER,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_product_category (
    id               SERIAL PRIMARY KEY,
    product_category_key INTEGER,
    product_category_name TEXT NOT NULL,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_product_category_link (
    id               SERIAL PRIMARY KEY,
    product_category_link_key INTEGER,
    product_key BIGINT NOT NULL,
    product_category_key BIGINT NOT NULL,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_date (
    id               BIGSERIAL PRIMARY KEY,
    year             INTEGER NOT NULL,
    month            INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    day              INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
    hour             INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
    minute           INTEGER NOT NULL CHECK (minute BETWEEN 0 AND 59),
    second           INTEGER NOT NULL CHECK (second BETWEEN 0 AND 59),
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS dim_check (
    id               SERIAL PRIMARY KEY,
    check_key        BIGINT NOT NULL,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

CREATE TABLE IF NOT EXISTS deal_fact (
    id               SERIAL PRIMARY KEY,
    check_key        BIGINT NOT NULL, 
    customer_key     BIGINT NOT NULL,
    date_key         BIGINT NOT NULL,
    price INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    product_key      BIGINT NOT NULL,
    branch_key       BIGINT NOT NULL,
    rowguid          UUID NOT NULL DEFAULT gen_random_uuid()
);

