-- Gold model template: explicit projections, aggregated metrics, idempotent creation.
CREATE OR REPLACE TABLE gold_daily_metrics AS
SELECT
    status,
    COUNT(*) AS total_records
FROM silver_my_dataset
GROUP BY status
ORDER BY total_records DESC;
