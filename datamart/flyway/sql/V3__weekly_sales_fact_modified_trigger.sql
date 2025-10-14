CREATE OR REPLACE FUNCTION set_modified_date()
RETURNS TRIGGER AS $$
BEGIN
    NEW.date_modified := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_weekly_sales_fact_set_modified_date ON weekly_sales_fact;
CREATE TRIGGER trg_weekly_sales_fact_set_modified_date
BEFORE UPDATE ON weekly_sales_fact
FOR EACH ROW
EXECUTE FUNCTION set_modified_date();


