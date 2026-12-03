CREATE INDEX idx_fact_promotion ON fact_transaction(PRODUCT_ID,STORE_ID,WEEK_NO);
CREATE INDEX idx_fact_basket_product ON fact_transaction(BASKET_ID,PRODUCT_ID);
CREATE INDEX idx_promotion_key_payload ON promotion_record(PRODUCT_ID,STORE_ID,WEEK_NO,display,mailer);

INSERT INTO promotion_key
SELECT k.PRODUCT_ID,k.STORE_ID,k.WEEK_NO,
 count(r.SOURCE_LINE),count(DISTINCT r.display),count(DISTINCT r.mailer),
 CASE WHEN count(r.SOURCE_LINE)=0 THEN NULL ELSE max(r.display!='0') END
FROM (SELECT DISTINCT PRODUCT_ID,STORE_ID,WEEK_NO FROM fact_transaction) k
LEFT JOIN promotion_record r USING(PRODUCT_ID,STORE_ID,WEEK_NO)
GROUP BY k.PRODUCT_ID,k.STORE_ID,k.WEEK_NO;

-- No metric aggregates are executed here. This view preserves the fact grain.
CREATE VIEW transaction_with_promotion AS
SELECT t.*, k.record_count,k.display_variant_count,k.mailer_variant_count,k.has_display,
 CASE WHEN k.record_count=0 THEN 'unmatched'
      WHEN k.has_display=1 THEN 'matched_display'
      ELSE 'matched_zero_only' END AS promotion_state
FROM fact_transaction t LEFT JOIN promotion_key k USING(PRODUCT_ID,STORE_ID,WEEK_NO);
