-- Gold layer model: aggregated metrics only, zero raw PII.
-- Reads from anonymized Silver table `silver_example_users`.
CREATE OR REPLACE TABLE gold_users_by_country AS
SELECT
    country_code,
    age AS age_bucket,
    COUNT(*) AS total_users,
    COUNT(DISTINCT user_id) AS unique_hashed_users
FROM silver_example_users
GROUP BY country_code, age
ORDER BY total_users DESC;
