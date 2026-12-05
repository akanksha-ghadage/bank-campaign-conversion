# Data dictionary

The analysis uses the original UCI `bank-full.csv`. A campaign record is one row in that file. It carries the last recorded contact's attributes and a final subscription outcome. The release has no stable customer identifier, no outcome by individual attempt and no year field. Refer to the bundled `data/bank-names.txt` for the version-specific source definitions. [UCI Bank Marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing)

## Clean campaign records

| Clean field | Source | Type and domain | Definition and treatment |
|---|---|---|---|
| `source_row` | Derived from file position | Positive integer | Data-row number starting at 1 after the header. Audit key tied to this file and its order. |
| `contact_type` | `contact` | Text, `cellular`, `telephone`, `unknown` | Communication method of the last recorded contact. Preserve unknowns. Earlier attempts may have used another channel. |
| `last_contact_month` | `month` | Text, `jan` to `dec`, `unknown` | Month of year of the last recorded contact. Charts pool the recorded years. |
| `month_sort` | Derived from `month` | Integer, 1–13 | Calendar order. Unknown sorts after December. |
| `campaign_contacts` | `campaign` | Positive integer | Number of contacts recorded for this campaign record, including the last one. Blank, non-integer and nonpositive values fail eligibility. |
| `prior_outcome` | `poutcome` | Text, `failure`, `other`, `success`, `unknown` | Outcome of a previous marketing campaign. Unknown remains a visible value and is distinct from the prior-contact status. |
| `pdays` | `pdays` | Nullable integer, −1 or greater | Days since prior campaign contact. The documented −1 sentinel means the person had no prior campaign contact. |
| `prior_contact_group` | Derived from `pdays` | Text, `never previously contacted`, `previously contacted`, `unknown` | −1 maps to never, any nonnegative value maps to previously contacted, and blank or invalid input maps to unknown. |
| `last_duration_seconds` | `duration` | Nullable nonnegative integer | Duration of the last contact in seconds, available after the call. Retrospective only. Zero is a valid recorded value. |
| `subscription_outcome` | `y` | Text, `yes`, `no` | Recorded final term-deposit outcome. Any other value fails eligibility. |

Text fields are trimmed and lowercased. In channel, month and prior outcome, empty or unmapped values are assigned to the visible unknown category and counted separately from literal source unknowns. Prior-contact status comes from `pdays` even when prior outcome is unknown. See the quality log for this release's actual counts.

## SQL views and report fields

| Field | Definition |
|---|---|
| `subscribed` | 1 for a `yes` outcome and 0 for a `no` outcome. |
| `band_label`, `band_sort` | SQLite lookup joins on the campaign count. Bands are 1, 2–3, 4–5 and 6+ attempts with sort keys 1–4. |
| `eligible_records` | Number of eligible campaign records in the group. The denominator for conversion. |
| `subscribed_records` | Sum of the subscription indicator. The denominator for attempts per subscription. |
| `contact_attempts` | Sum of `campaign_contacts` across eligible records, including non-subscribers. |
| `conversion_rate` | Subscribed records divided by eligible records. Display as a percentage. Blank when there are no eligible records. |
| `attempts_per_subscription` | Recorded contact attempts divided by subscribed records. Blank when there are zero subscriptions. |
| `overall_conversion_rate` | Rate for the full eligible historical file. The rank benchmark uses its unrounded value. |
| `outreach_rank` | Dense rank by descending total attempts within segments strictly below the overall historical conversion rate and with at least 100 eligible records. Ties share a rank. Segments outside the rule have blank rank. A report slice preserves each selected segment's historical rank. |
| Power BI `Segment` | Contact type, contact band and prior outcome shown together. The scatter chart uses one point per appearing segment. |
| Power BI `Rank scope` | Internal marker separating report rows with a historical rank from other rows for the ranked visual. |

A segment is contact type × contact-count band × prior campaign outcome. The Power BI import uses additive SQL cells at segment × last-contact month × prior-contact group. The measures sum cell counts and compute ratios after aggregation. The number of import cells is unrelated to the eligible-record KPI.

The source attribution and license for the original and adapted data are in the project README.
