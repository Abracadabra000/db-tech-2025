ALTER TABLE weekly_sales_fact
  ADD CONSTRAINT fk_weekly_sales_fact_week FOREIGN KEY (week_id) REFERENCES dim_week(id) ON DELETE RESTRICT,
  ADD CONSTRAINT fk_weekly_sales_fact_branch FOREIGN KEY (branch_id) REFERENCES dim_branch(id) ON DELETE RESTRICT;
