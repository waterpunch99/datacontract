-- Every SELECT returns the number of violating groups/rows.
-- @name observed_basket_product_key
SELECT count(*) FROM (
 SELECT BASKET_ID,PRODUCT_ID FROM fact_transaction
 GROUP BY BASKET_ID,PRODUCT_ID HAVING count(*)>1
);

-- @name observed_basket_context
SELECT count(*) FROM (
 SELECT BASKET_ID FROM fact_transaction GROUP BY BASKET_ID
 HAVING count(DISTINCT household_key)>1 OR count(DISTINCT STORE_ID)>1
 OR count(DISTINCT DAY)>1 OR count(DISTINCT WEEK_NO)>1 OR count(DISTINCT TRANS_TIME)>1
);

-- @name money_conversion
SELECT count(*) FROM fact_transaction
WHERE SALES_VALUE_CENTS IS NOT otmc_cents(SALES_VALUE)
 OR RETAIL_DISC_CENTS IS NOT otmc_cents(RETAIL_DISC)
 OR COUPON_DISC_CENTS IS NOT otmc_cents(COUPON_DISC)
 OR COUPON_MATCH_DISC_CENTS IS NOT otmc_cents(COUPON_MATCH_DISC);

-- @name promotion_domains
SELECT count(*) FROM promotion_record
WHERE display IS NULL OR display NOT IN ('0','1','2','3','4','5','6','7','9','A')
 OR mailer IS NULL OR mailer NOT IN ('0','A','C','D','F','H','J','L','P','X','Z');

-- @name summary_coverage
SELECT count(*) FROM fact_transaction t
WHERE NOT EXISTS (SELECT 1 FROM promotion_key k
 WHERE k.PRODUCT_ID=t.PRODUCT_ID AND k.STORE_ID=t.STORE_ID AND k.WEEK_NO=t.WEEK_NO);

-- @name summary_no_extra_keys
SELECT count(*) FROM promotion_key k
WHERE NOT EXISTS (SELECT 1 FROM fact_transaction t
 WHERE k.PRODUCT_ID=t.PRODUCT_ID AND k.STORE_ID=t.STORE_ID AND k.WEEK_NO=t.WEEK_NO);

-- @name summary_consistency
SELECT count(*) FROM promotion_key k
WHERE k.record_count != (SELECT count(*) FROM promotion_record r WHERE r.PRODUCT_ID=k.PRODUCT_ID AND r.STORE_ID=k.STORE_ID AND r.WEEK_NO=k.WEEK_NO)
 OR k.display_variant_count != (SELECT count(DISTINCT display) FROM promotion_record r WHERE r.PRODUCT_ID=k.PRODUCT_ID AND r.STORE_ID=k.STORE_ID AND r.WEEK_NO=k.WEEK_NO)
 OR k.mailer_variant_count != (SELECT count(DISTINCT mailer) FROM promotion_record r WHERE r.PRODUCT_ID=k.PRODUCT_ID AND r.STORE_ID=k.STORE_ID AND r.WEEK_NO=k.WEEK_NO)
 OR k.has_display IS NOT (SELECT max(display!='0') FROM promotion_record r WHERE r.PRODUCT_ID=k.PRODUCT_ID AND r.STORE_ID=k.STORE_ID AND r.WEEK_NO=k.WEEK_NO);

-- @name joined_lineage_multiplicity
SELECT count(*) FROM (
 SELECT SOURCE_FILE_ID,SOURCE_LINE FROM transaction_with_promotion
 GROUP BY SOURCE_FILE_ID,SOURCE_LINE HAVING count(*)!=1
);

-- @name joined_lineage_missing
SELECT count(*) FROM fact_transaction t
WHERE NOT EXISTS (SELECT 1 FROM transaction_with_promotion v
 WHERE v.SOURCE_FILE_ID=t.SOURCE_FILE_ID AND v.SOURCE_LINE=t.SOURCE_LINE);

-- @name joined_lineage_extra
SELECT count(*) FROM transaction_with_promotion v
WHERE NOT EXISTS (SELECT 1 FROM fact_transaction t
 WHERE v.SOURCE_FILE_ID=t.SOURCE_FILE_ID AND v.SOURCE_LINE=t.SOURCE_LINE);

-- @name joined_money_conservation
SELECT (SELECT sum(SALES_VALUE_CENTS) FROM fact_transaction)
 IS NOT (SELECT sum(SALES_VALUE_CENTS) FROM transaction_with_promotion);

-- @name time_format
SELECT count(*) FROM fact_transaction WHERE TRANS_TIME<0 OR TRANS_TIME>2359 OR TRANS_TIME%100>59;

-- @name observed_day_week_alignment
SELECT count(*) FROM fact_transaction WHERE WEEK_NO != CAST((DAY+1)/7 AS INTEGER)+1;

-- @name nonpositive_ids
SELECT count(*) FROM fact_transaction
WHERE household_key<=0 OR BASKET_ID<=0 OR PRODUCT_ID<=0 OR STORE_ID<=0;

-- @name negative_quantity
SELECT count(*) FROM fact_transaction WHERE QUANTITY<0;
