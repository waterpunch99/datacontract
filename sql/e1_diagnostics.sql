-- E1 explanatory diagnostic only. Unit: original transaction key / source row.
-- Does not change primary definitions, scope, metrics or case selection.
WITH multiple AS (
  SELECT k.PRODUCT_ID,k.STORE_ID,k.WEEK_NO,k.record_count,
    sum(CASE WHEN r.display<>'0' THEN 1 ELSE 0 END) AS qualified_records
  FROM promotion_key k JOIN promotion_record r USING(PRODUCT_ID,STORE_ID,WEEK_NO)
  WHERE k.record_count>1
  GROUP BY k.PRODUCT_ID,k.STORE_ID,k.WEEK_NO,k.record_count
), per_transaction AS (
  SELECT t.SOURCE_LINE,t.SALES_VALUE_CENTS,m.record_count,m.qualified_records
  FROM fact_transaction t JOIN multiple m USING(PRODUCT_ID,STORE_ID,WEEK_NO)
)
SELECT count(*) AS multiple_relation_transaction_rows,
  coalesce(sum(record_count-1),0) AS extra_S1_join_rows,
  coalesce(sum(SALES_VALUE_CENTS*(record_count-1)),0) AS extra_S1_cents,
  coalesce(max(qualified_records),0) AS max_qualified_records_per_multiple_key,
  coalesce(sum(CASE WHEN qualified_records>1 THEN 1 ELSE 0 END),0) AS multiple_qualified_source_rows,
  coalesce(sum(SALES_VALUE_CENTS*(qualified_records-CASE WHEN qualified_records>0 THEN 1 ELSE 0 END)),0) AS extra_C3_cents
FROM per_transaction;
