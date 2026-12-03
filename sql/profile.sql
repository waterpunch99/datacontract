-- Profiling only. No A/B/C models or experiments are implemented here.
-- Each named SELECT is exported to results/profile/<name>.csv.
-- Money *_cents: diagnostic HALF_EVEN row rounding; original columns are TEXT.

-- @name transaction_overview
SELECT count(*) AS rows, count(DISTINCT BASKET_ID) AS baskets,
 count(DISTINCT household_key) AS households, count(DISTINCT PRODUCT_ID) AS products,
 count(DISTINCT STORE_ID) AS stores, min(DAY) AS min_day, max(DAY) AS max_day,
 min(WEEK_NO) AS min_week, max(WEEK_NO) AS max_week,
 sum(SALES_VALUE_cents) AS retailer_cents,
 sum(COUPON_DISC_cents) AS manufacturer_coupon_cents,
 sum(RETAIL_DISC_cents) AS loyalty_discount_cents,
 sum(COUPON_MATCH_DISC_cents) AS coupon_match_cents,
 sum(SALES_VALUE_cents+COUPON_DISC_cents) AS customer_burden_candidate_cents,
 sum(QUANTITY=0) AS zero_quantity_rows,
 sum(QUANTITY<0) AS negative_quantity_rows,
 sum(SALES_VALUE_cents<0) AS negative_sales_rows,
 sum(SALES_VALUE_cents=0) AS zero_sales_rows,
 sum(SALES_VALUE_cents+COUPON_DISC_cents<0) AS negative_burden_candidate_rows,
 sum(TRANS_TIME<0 OR TRANS_TIME>2359 OR TRANS_TIME%100>59) AS invalid_hhmm_rows
FROM transaction_data;

-- @name basket_consistency
SELECT count(*) AS baskets, sum(hh>1) AS multiple_households,
 sum(st>1) AS multiple_stores, sum(dy>1) AS multiple_days,
 sum(wk>1) AS multiple_weeks, sum(tm>1) AS multiple_times
FROM (SELECT BASKET_ID, count(DISTINCT household_key) hh,
 count(DISTINCT STORE_ID) st, count(DISTINCT DAY) dy,
 count(DISTINCT WEEK_NO) wk, count(DISTINCT TRANS_TIME) tm
 FROM transaction_data GROUP BY BASKET_ID);

-- @name day_week_mapping
SELECT WEEK_NO, min(DAY) AS min_day, max(DAY) AS max_day,
 count(DISTINCT DAY) AS observed_days, count(*) AS rows,
 sum(WEEK_NO != CAST((DAY+5)/7 AS INTEGER)) AS offset_candidate_mismatch,
 sum(WEEK_NO != CAST((DAY-1)/7 AS INTEGER)+1) AS conventional_candidate_mismatch
FROM transaction_data GROUP BY WEEK_NO ORDER BY WEEK_NO;

-- @name transaction_weekly
SELECT WEEK_NO, count(*) AS rows, count(DISTINCT BASKET_ID) AS baskets,
 sum(SALES_VALUE_cents) AS retailer_cents,
 sum(SALES_VALUE_cents+COUPON_DISC_cents) AS customer_burden_candidate_cents
FROM transaction_data GROUP BY WEEK_NO ORDER BY WEEK_NO;

-- @name observed_day_week_pairs
SELECT DAY,WEEK_NO,count(*) AS rows FROM transaction_data GROUP BY DAY,WEEK_NO ORDER BY DAY,WEEK_NO;

-- @name quantity_by_department
SELECT p.DEPARTMENT, count(*) AS rows, min(t.QUANTITY) AS min_quantity,
 max(t.QUANTITY) AS max_quantity, sum(t.QUANTITY=0) AS zero_quantity_rows,
 sum(t.QUANTITY>100) AS over_100_quantity_rows,
 sum(t.SALES_VALUE_cents) AS retailer_cents
FROM transaction_data t LEFT JOIN product p USING (PRODUCT_ID)
GROUP BY p.DEPARTMENT ORDER BY rows DESC;

-- @name campaign_summary
SELECT d.DESCRIPTION, count(DISTINCT d.CAMPAIGN) AS campaigns,
 min(d.START_DAY) AS min_start, max(d.END_DAY) AS max_end,
 count(t.source_row) AS household_campaign_rows,
 count(DISTINCT t.household_key) AS households
FROM campaign_desc d LEFT JOIN campaign_table t USING (CAMPAIGN)
GROUP BY d.DESCRIPTION ORDER BY d.DESCRIPTION;

-- @name coupon_upc_scope
SELECT count(*) AS coupon_upcs, sum(campaigns>1) AS upcs_multiple_campaigns,
 max(campaigns) AS max_campaigns, max(products) AS max_products
FROM (SELECT COUPON_UPC, count(DISTINCT CAMPAIGN) campaigns,
 count(DISTINCT PRODUCT_ID) products FROM coupon GROUP BY COUPON_UPC);

-- @name coupon_product_campaign_multiplicity
SELECT count(*) AS product_campaign_groups, sum(n>1) AS multiple_coupon_groups,
 max(n) AS max_coupons_per_product_campaign
FROM (SELECT PRODUCT_ID,CAMPAIGN,count(DISTINCT COUPON_UPC) n
 FROM coupon GROUP BY PRODUCT_ID,CAMPAIGN);

-- @name redemption_timing
SELECT count(*) AS redemption_rows,
 sum(d.CAMPAIGN IS NULL) AS missing_campaign,
 sum(r.DAY<d.START_DAY OR r.DAY>d.END_DAY) AS outside_campaign_days,
 sum(NOT EXISTS (SELECT 1 FROM campaign_table t WHERE t.household_key=r.household_key
 AND t.CAMPAIGN=r.CAMPAIGN)) AS missing_household_campaign,
 sum(NOT EXISTS (SELECT 1 FROM coupon c WHERE c.COUPON_UPC=r.COUPON_UPC
 AND c.CAMPAIGN=r.CAMPAIGN)) AS missing_coupon_campaign
FROM coupon_redempt r LEFT JOIN campaign_desc d USING (CAMPAIGN);

-- @name causal_overview
SELECT count(*) AS rows, count(DISTINCT PRODUCT_ID) AS products,
 count(DISTINCT STORE_ID) AS stores, min(WEEK_NO) AS min_week, max(WEEK_NO) AS max_week
FROM causal_data;

-- @name causal_codes
SELECT display, mailer, count(*) AS rows FROM causal_data
GROUP BY display,mailer ORDER BY display,mailer;

-- @name join_product
SELECT count(*) AS joined_rows,count(DISTINCT t.source_row) AS source_rows,
 sum(p.source_row IS NULL) AS unmatched_rows,
 sum(t.SALES_VALUE_cents) AS joined_retailer_cents
FROM transaction_data t LEFT JOIN product p USING (PRODUCT_ID);

-- @name join_demographic
SELECT count(*) AS joined_rows,count(DISTINCT t.source_row) AS source_rows,
 sum(d.source_row IS NULL) AS unmatched_rows,
 sum(t.SALES_VALUE_cents) AS joined_retailer_cents,
 sum(CASE WHEN d.source_row IS NOT NULL THEN t.SALES_VALUE_cents ELSE 0 END) AS matched_retailer_cents
FROM transaction_data t LEFT JOIN hh_demographic d USING (household_key);

-- @name join_coupon_product_only
SELECT count(*) AS joined_rows,count(DISTINCT t.source_row) AS source_rows,
 sum(c.source_row IS NULL) AS unmatched_rows,
 sum(t.SALES_VALUE_cents) AS joined_retailer_cents
FROM transaction_data t LEFT JOIN coupon c USING (PRODUCT_ID);

-- @name join_causal_exact_keys
SELECT count(*) AS joined_rows,count(DISTINCT t.source_row) AS source_rows,
 sum(c.source_row IS NULL) AS unmatched_rows,
 sum(t.SALES_VALUE_cents) AS joined_retailer_cents
FROM transaction_data t LEFT JOIN causal_data c
ON t.PRODUCT_ID=c.PRODUCT_ID AND t.STORE_ID=c.STORE_ID AND t.WEEK_NO=c.WEEK_NO;

-- @name join_causal_weight_check
SELECT count(*) AS source_rows,
 sum(COALESCE(k.n,1)) AS expected_left_join_rows,
 sum(t.SALES_VALUE_cents*COALESCE(k.n,1)) AS expected_joined_retailer_cents,
 sum(k.n IS NULL) AS unmatched_rows, sum(k.n>1) AS fanout_source_rows,
 max(k.n) AS max_matches
FROM transaction_data t LEFT JOIN audit_causal_key_counts k
ON t.PRODUCT_ID=k.PRODUCT_ID AND t.STORE_ID=k.STORE_ID AND t.WEEK_NO=k.WEEK_NO;

-- @name causal_key_distribution
SELECT n AS rows_per_key,count(*) AS keys FROM audit_causal_key_counts GROUP BY n ORDER BY n;

-- @name causal_conflicting_attributes
SELECT count(*) AS duplicate_keys, sum(displays>1) AS differing_display,
 sum(mailers>1) AS differing_mailer, sum(displays>1 AND mailers>1) AS both_differ,
 min(wk) AS min_week,max(wk) AS max_week
FROM (SELECT c.PRODUCT_ID,c.STORE_ID,c.WEEK_NO AS wk,
 count(DISTINCT c.display) AS displays,count(DISTINCT c.mailer) AS mailers
 FROM audit_causal_key_counts k JOIN causal_data c
 USING(PRODUCT_ID,STORE_ID,WEEK_NO) WHERE k.n>1
 GROUP BY c.PRODUCT_ID,c.STORE_ID,c.WEEK_NO);

-- @name redemption_join_ambiguity
SELECT count(*) AS redemptions, sum(candidate_lines=0) AS no_candidate,
 sum(candidate_lines=1) AS single_candidate, sum(candidate_lines>1) AS multiple_candidates,
 max(candidate_lines) AS max_candidate_lines
FROM (SELECT r.source_row, count(t.source_row) candidate_lines
 FROM coupon_redempt r LEFT JOIN transaction_data t
 ON t.household_key=r.household_key AND t.DAY=r.DAY
 AND EXISTS (SELECT 1 FROM coupon c WHERE c.COUPON_UPC=r.COUPON_UPC
 AND c.CAMPAIGN=r.CAMPAIGN AND c.PRODUCT_ID=t.PRODUCT_ID)
 GROUP BY r.source_row);
