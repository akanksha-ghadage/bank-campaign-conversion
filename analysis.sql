-- SQLite 3.25+ (window functions). The notebook loads data/campaign_clean.csv
-- as campaign_clean and runs this file. Each SELECT at the end is a report.
PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS report_input;
DROP VIEW IF EXISTS ranked_segments;
DROP VIEW IF EXISTS segment_kpis;
DROP VIEW IF EXISTS overall_kpis;
DROP VIEW IF EXISTS campaign_analysis;
DROP TABLE IF EXISTS contact_band_lookup;
DROP TABLE IF EXISTS analysis_settings;

CREATE TABLE analysis_settings (
    min_group_size INTEGER NOT NULL CHECK (min_group_size > 0)
);
INSERT INTO analysis_settings VALUES (100);

CREATE TABLE contact_band_lookup (
    band_sort INTEGER PRIMARY KEY,
    band_label TEXT NOT NULL UNIQUE,
    min_contacts INTEGER NOT NULL UNIQUE CHECK (min_contacts > 0),
    max_contacts INTEGER CHECK (max_contacts >= min_contacts)
);
INSERT INTO contact_band_lookup VALUES
    (1, '1',   1, 1),
    (2, '2–3', 2, 3),
    (3, '4–5', 4, 5),
    (4, '6+',  6, NULL);

CREATE VIEW campaign_analysis AS
SELECT
    c.source_row,
    c.contact_type,
    c.last_contact_month,
    c.month_sort,
    c.campaign_contacts,
    c.prior_outcome,
    c.prior_contact_group,
    c.subscription_outcome,
    CASE c.subscription_outcome WHEN 'yes' THEN 1 ELSE 0 END AS subscribed,
    b.band_sort,
    b.band_label
FROM campaign_clean AS c
JOIN contact_band_lookup AS b
    ON c.campaign_contacts >= b.min_contacts
   AND (b.max_contacts IS NULL OR c.campaign_contacts <= b.max_contacts);

CREATE VIEW overall_kpis AS
SELECT
    COUNT(*) AS eligible_records,
    COALESCE(SUM(subscribed), 0) AS subscribed_records,
    COALESCE(SUM(campaign_contacts), 0) AS contact_attempts,
    1.0 * SUM(subscribed) / NULLIF(COUNT(*), 0) AS conversion_rate,
    1.0 * SUM(campaign_contacts) / NULLIF(SUM(subscribed), 0)
        AS attempts_per_subscription
FROM campaign_analysis;

CREATE VIEW segment_kpis AS
SELECT
    contact_type,
    band_sort,
    band_label,
    prior_outcome,
    COUNT(*) AS eligible_records,
    SUM(subscribed) AS subscribed_records,
    SUM(campaign_contacts) AS contact_attempts,
    1.0 * SUM(subscribed) / NULLIF(COUNT(*), 0) AS conversion_rate,
    1.0 * SUM(campaign_contacts) / NULLIF(SUM(subscribed), 0)
        AS attempts_per_subscription
FROM campaign_analysis
GROUP BY contact_type, band_sort, band_label, prior_outcome;

-- Compare unrounded rates against the full eligible population. Ties in total
-- attempts share a rank. Secondary display sorting does not change the rank.
CREATE VIEW ranked_segments AS
WITH below_overall AS (
    SELECT *
    FROM segment_kpis
    WHERE eligible_records >= (SELECT min_group_size FROM analysis_settings)
      AND conversion_rate < (SELECT conversion_rate FROM overall_kpis)
)
SELECT
    DENSE_RANK() OVER (ORDER BY contact_attempts DESC) AS outreach_rank,
    *,
    (SELECT conversion_rate FROM overall_kpis) AS overall_conversion_rate
FROM below_overall;

-- Portable Power BI input. Its cells are additive and collectively cover all
-- eligible records. Joining the historical rank leaves other cells visible.
CREATE VIEW report_input AS
SELECT
    c.contact_type,
    c.band_sort,
    c.band_label,
    c.prior_outcome,
    c.last_contact_month,
    c.month_sort,
    c.prior_contact_group,
    COUNT(*) AS eligible_records,
    SUM(c.subscribed) AS subscribed_records,
    SUM(c.campaign_contacts) AS contact_attempts,
    r.outreach_rank
FROM campaign_analysis AS c
LEFT JOIN ranked_segments AS r
    ON c.contact_type = r.contact_type
   AND c.band_sort = r.band_sort
   AND c.prior_outcome = r.prior_outcome
GROUP BY c.contact_type, c.band_sort, c.band_label, c.prior_outcome,
         c.last_contact_month, c.month_sort, c.prior_contact_group, r.outreach_rank;

-- A. Overall checks and KPIs.
SELECT * FROM overall_kpis;

-- B. Band comparison.
SELECT
    band_label,
    COUNT(*) AS eligible_records,
    SUM(subscribed) AS subscribed_records,
    SUM(campaign_contacts) AS contact_attempts,
    1.0 * SUM(subscribed) / NULLIF(COUNT(*), 0) AS conversion_rate,
    1.0 * SUM(campaign_contacts) / NULLIF(SUM(subscribed), 0)
        AS attempts_per_subscription
FROM campaign_analysis
GROUP BY band_sort, band_label
ORDER BY band_sort;

-- C. All observed contact type × band × prior outcome segments, including
-- small groups for descriptive context.
SELECT * FROM segment_kpis ORDER BY contact_type, band_sort, prior_outcome;

-- D. Operational priority list.
SELECT *
FROM ranked_segments
ORDER BY outreach_rank, contact_type, band_sort, prior_outcome;

-- E. Last-contact month of year. The release has no year column.
SELECT
    last_contact_month,
    COUNT(*) AS eligible_records,
    SUM(subscribed) AS subscribed_records,
    SUM(campaign_contacts) AS contact_attempts,
    1.0 * SUM(subscribed) / NULLIF(COUNT(*), 0) AS conversion_rate,
    1.0 * SUM(campaign_contacts) / NULLIF(SUM(subscribed), 0)
        AS attempts_per_subscription
FROM campaign_analysis
GROUP BY month_sort, last_contact_month
ORDER BY month_sort;

-- F. Prior-contact history, separate from the prior outcome category.
SELECT
    prior_contact_group,
    prior_outcome,
    COUNT(*) AS eligible_records,
    SUM(subscribed) AS subscribed_records,
    SUM(campaign_contacts) AS contact_attempts,
    1.0 * SUM(subscribed) / NULLIF(COUNT(*), 0) AS conversion_rate,
    1.0 * SUM(campaign_contacts) / NULLIF(SUM(subscribed), 0)
        AS attempts_per_subscription
FROM campaign_analysis
GROUP BY prior_contact_group, prior_outcome
ORDER BY prior_contact_group, prior_outcome;
