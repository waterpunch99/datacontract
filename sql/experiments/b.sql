-- @name sales_all
SELECT sum(SALES_VALUE_CENTS) AS cents,count(*) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows FROM fact_transaction;
-- @name sales_week
SELECT WEEK_NO AS group_key,sum(SALES_VALUE_CENTS) AS cents,count(*) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows FROM fact_transaction GROUP BY WEEK_NO;
-- @name product
SELECT t.PRODUCT_ID AS group_key,sum(t.SALES_VALUE_CENTS) AS cents,count(*) AS row_count,count(DISTINCT t.SOURCE_LINE) AS unique_rows
FROM fact_transaction t LEFT JOIN dim_product p USING(PRODUCT_ID) GROUP BY t.PRODUCT_ID;
-- @name promotion_all
SELECT sum(SALES_VALUE_CENTS) AS s1_cents,
 sum(CASE WHEN has_display=1 THEN SALES_VALUE_CENTS ELSE 0 END) AS c3_cents,
 count(*) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows,
 sum(CASE WHEN has_display=1 THEN 1 ELSE 0 END) AS qualified_rows,
 count(DISTINCT CASE WHEN has_display=1 THEN SOURCE_LINE END) AS qualified_unique_rows,
 count(DISTINCT CASE WHEN record_count>0 THEN SOURCE_LINE END) AS matched_unique_rows
FROM transaction_with_promotion;
-- @name promotion_week
SELECT WEEK_NO AS group_key,
 sum(SALES_VALUE_CENTS) AS s1_cents,
 sum(CASE WHEN has_display=1 THEN SALES_VALUE_CENTS ELSE 0 END) AS c3_cents,
 count(*) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows,
 sum(CASE WHEN has_display=1 THEN 1 ELSE 0 END) AS qualified_rows,
 count(DISTINCT CASE WHEN has_display=1 THEN SOURCE_LINE END) AS qualified_unique_rows,
 count(DISTINCT CASE WHEN record_count>0 THEN SOURCE_LINE END) AS matched_unique_rows
FROM transaction_with_promotion GROUP BY WEEK_NO;
