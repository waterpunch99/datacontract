-- SYN J01: only STORE_ID is removed from the registered relation join.
-- A multiplicity ledger is mathematically equivalent to materializing fanout.
CREATE TEMP TABLE j01_counts AS
SELECT PRODUCT_ID,WEEK_NO,count(*) AS copies,
 sum(CASE WHEN has_display=1 THEN 1 ELSE 0 END) AS display_copies,
 sum(record_count>0) AS matched_copies
FROM promotion_key GROUP BY PRODUCT_ID,WEEK_NO;
CREATE UNIQUE INDEX temp.idx_j01_counts ON j01_counts(PRODUCT_ID,WEEK_NO);
CREATE TEMP VIEW j01_ledger AS
SELECT t.*,k.copies,k.display_copies,k.matched_copies
FROM fact_transaction t LEFT JOIN j01_counts k USING(PRODUCT_ID,WEEK_NO);
