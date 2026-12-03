-- @name sales_all
SELECT sum(SALES_VALUE_CENTS) AS cents,count(*) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows FROM fact_transaction;
-- @name sales_week
SELECT WEEK_NO AS group_key,sum(SALES_VALUE_CENTS) AS cents,count(*) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows FROM fact_transaction GROUP BY WEEK_NO;
-- @name product
SELECT t.PRODUCT_ID AS group_key,sum(t.SALES_VALUE_CENTS) AS cents,count(*) AS row_count,count(DISTINCT t.SOURCE_LINE) AS unique_rows
FROM fact_transaction t LEFT JOIN dim_product p USING(PRODUCT_ID) GROUP BY t.PRODUCT_ID;
-- @name promotion_all
SELECT sum(SALES_VALUE_CENTS*copies) AS s1_cents,
 sum(SALES_VALUE_CENTS*display_copies) AS c3_cents,
 sum(copies) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows,
 sum(display_copies) AS qualified_rows,
 count(DISTINCT CASE WHEN display_copies>0 THEN SOURCE_LINE END) AS qualified_unique_rows,
 count(DISTINCT CASE WHEN matched_copies>0 THEN SOURCE_LINE END) AS matched_unique_rows FROM j01_ledger;
-- @name promotion_week
SELECT WEEK_NO AS group_key,sum(SALES_VALUE_CENTS*copies) AS s1_cents,
 sum(SALES_VALUE_CENTS*display_copies) AS c3_cents,
 sum(copies) AS row_count,count(DISTINCT SOURCE_LINE) AS unique_rows,
 sum(display_copies) AS qualified_rows,
 count(DISTINCT CASE WHEN display_copies>0 THEN SOURCE_LINE END) AS qualified_unique_rows,
 count(DISTINCT CASE WHEN matched_copies>0 THEN SOURCE_LINE END) AS matched_unique_rows FROM j01_ledger GROUP BY WEEK_NO;
