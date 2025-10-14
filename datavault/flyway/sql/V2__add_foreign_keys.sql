ALTER TABLE deal_fact
  ADD CONSTRAINT fk_deal_fact_customer FOREIGN KEY (customer_key) REFERENCES dim_customer(id) ON DELETE RESTRICT,
  ADD CONSTRAINT fk_deal_fact_date     FOREIGN KEY (date_key)     REFERENCES dim_date(id)        ON DELETE RESTRICT,
  ADD CONSTRAINT fk_deal_fact_product    FOREIGN KEY (product_key)    REFERENCES dim_product(id)    ON DELETE RESTRICT,
  ADD CONSTRAINT fk_deal_fact_branch     FOREIGN KEY (branch_key)     REFERENCES dim_branch(id)     ON DELETE RESTRICT;


ALTER TABLE dim_product_category_link
  ADD CONSTRAINT fk_dim_product_category_link_product FOREIGN KEY (product_key) REFERENCES dim_product(id) ON DELETE RESTRICT,
  ADD CONSTRAINT fk_dim_product_category_link_product_category FOREIGN KEY (product_category_key) REFERENCES dim_product_category(id) ON DELETE RESTRICT;