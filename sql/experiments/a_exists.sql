-- Raw profiling staging only; no shared model or B/C tables.
-- a_exists: registered rules, not an empirical team behavior model.
-- @name sales_all
SELECT sum(t.SALES_VALUE_cents) AS cents,count(*) AS row_count,count(DISTINCT t.source_row) AS unique_rows FROM transaction_data t;
-- @name sales_week
SELECT t.WEEK_NO AS group_key,sum(t.SALES_VALUE_cents) AS cents,count(*) AS row_count,count(DISTINCT t.source_row) AS unique_rows FROM transaction_data t GROUP BY t.WEEK_NO;
-- @name product
SELECT t.PRODUCT_ID AS group_key,sum(t.SALES_VALUE_cents) AS cents,count(*) AS row_count,count(DISTINCT t.source_row) AS unique_rows
FROM transaction_data t LEFT JOIN product p ON p.PRODUCT_ID=t.PRODUCT_ID GROUP BY t.PRODUCT_ID;
-- @name promotion_all
SELECT sum(t.SALES_VALUE_cents) AS s1_cents,
 sum(CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0') THEN t.SALES_VALUE_cents ELSE 0 END) AS c3_cents,
 count(*) AS row_count, count(DISTINCT t.source_row) AS unique_rows,
 sum(CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0') THEN 1 ELSE 0 END) AS qualified_rows,
 count(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0') THEN t.source_row END) AS qualified_unique_rows,
 count(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO) THEN t.source_row END) AS matched_unique_rows
FROM transaction_data t ;
-- @name promotion_week
SELECT t.WEEK_NO AS group_key,sum(t.SALES_VALUE_cents) AS s1_cents,
 sum(CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0') THEN t.SALES_VALUE_cents ELSE 0 END) AS c3_cents,
 count(*) AS row_count, count(DISTINCT t.source_row) AS unique_rows,
 sum(CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0') THEN 1 ELSE 0 END) AS qualified_rows,
 count(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO AND c.display!='0') THEN t.source_row END) AS qualified_unique_rows,
 count(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM causal_data c WHERE c.PRODUCT_ID=t.PRODUCT_ID AND c.STORE_ID=t.STORE_ID AND c.WEEK_NO=t.WEEK_NO) THEN t.source_row END) AS matched_unique_rows
FROM transaction_data t  GROUP BY t.WEEK_NO;
