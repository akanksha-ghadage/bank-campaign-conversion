# Bank campaign conversion | UCI Bank Marketing

**Operations question.** Where should a bank use its limited outbound calling time, and which follow-up policy is worth testing?

**Finding.** Term-deposit conversion fell from **14.60% (2,561 / 17,544)** for one recorded contact to **5.81% (253 / 4,355)** for six or more contacts. The top below-average segment by outreach volume used **23,268 attempts for 150 subscriptions**. That segment combined cellular contact, unknown prior outcome and six or more attempts.

**Recommended test.** Randomize eligible cellular campaign records after five unanswered or non-converting attempts. Compare stopping with the usual outreach policy, then measure 30-day subscriptions and contact attempts per assigned record.

[View the decision memo](campaign_recommendation.pdf) · [Read the executed notebook](campaign_cleaning.ipynb) · [Inspect the ranked segments](data/ranked_segments.csv) · [Get the interactive preview](dashboard_preview.html) · [Read the SQL](analysis.sql)

![Conversion by contact band overall and separately for cellular, telephone and unknown contact type](charts/conversion_by_band_and_channel.png)

## What this project demonstrates

- **Data preparation and QA.** Imported and validated 45,211 campaign records in Pandas. Preserved unknown categories and documented exclusions and denominators.
- **SQL and Power BI.** Built a lookup-backed analysis view, ranked below-average segments with a SQL window function, and reconciled the embedded Power BI data to the Python and SQLite results.
- **Business interpretation.** Used NumPy and Matplotlib to check whether the pattern remained within each contact type. Defined a test that measures both conversion and outreach effort.

The file contains campaign records from a Portuguese bank between May 2008 and November 2010. It supplies no stable customer ID or full call history. The results describe associations between recorded contact patterns and conversion.

**Unfiltered KPIs** · 45,211 eligible records · 5,289 subscriptions · 11.70% conversion · 124,956 recorded attempts · 23.63 attempts per subscription.

## Open the report

Clone this repository or download its complete ZIP so the Power BI report and semantic-model folders stay together. Open **`power_bi/Bank Campaign Conversion.pbip`** in current Power BI Desktop on Windows. On a fresh download, select **Home → Refresh** to load the embedded SQL snapshot. The local project uses Power BI Project (PBIP), enhanced report (PBIR) and an imported semantic model. See Microsoft's project instructions if your installed build requires enabling preview options. [Power BI Desktop projects](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview) · [Desktop requirements](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop)

- **Campaign performance** includes four KPI cards, conversion by attempt band with denominators, a scatter plot of attempts versus conversion, and a scrollable ranked segment table. The scatter plot sizes each segment by its eligible records. Each chart includes eligible counts in its tooltips.
- **Timing and contact history** compares months of the year and prior-contact groups with denominator tables.
- Both pages have contact-type and prior-outcome slicers. Each page has its own selections. Clear both slicers on the performance page to return to the all-record view. The ranked table uses the full-data 11.70% benchmark and 100-record threshold, so filtering the table can leave gaps between historical ranks.
- For the [interactive preview](dashboard_preview.html), click **Download raw file** (the download arrow), then open the downloaded HTML in your browser. The preview uses the same SQL data and works offline.

The PBIR document files pass Microsoft's public JSON schemas. The embedded model data was decoded and reconciled to the SQLite data and filter subsets. A Windows Power BI Desktop session is still needed to verify the native rendering and refresh in the application.

### Verify the model in Power BI Desktop

After loading the report, verify that the unfiltered cards show **45,211**, **5,289**, **11.70%**, and **23.63**. The first-ranked segment should show **2,362 records**, **150 subscriptions**, **6.35%**, and **23,268 attempts**. Selecting **cellular** and prior outcome **unknown** should show **21,734 records** and **2,616 subscriptions**. Clear both slicers when done. For an independent model check, paste the following in the Desktop DAX query view.

```dax
EVALUATE
ROW (
    "Eligible", [Eligible records],
    "Subscribed", [Subscriptions],
    "Attempts", [Recorded attempts],
    "Conversion", [Conversion],
    "Attempts per subscription", [Attempts per subscription]
)
```

## Reproduce the analysis

Use Python 3.10+ from the extracted project directory. Create a virtual environment, activate it, run `python -m pip install -r requirements.txt` and run `python download_data.py` to retrieve the verified original public UCI CSV. Then open `campaign_cleaning.ipynb` with JupyterLab. The supplied notebook already contains its executed outputs.

1. Run the notebook from top to bottom to generate the cleaned records, exclusions ledger, quality log and charts. The notebook loads the clean CSV into SQLite, executes `analysis.sql`, compares the results to independent Pandas/NumPy calculations, and exports the ranked segments and the Power BI input cells.
2. To run the SQL separately, start SQLite 3.25+ in the project root. In its shell, run:

   ```text
   .mode csv
   .import data/campaign_clean.csv campaign_clean
   .read analysis.sql
   ```

   Run this against a fresh SQLite database. The query file creates reusable views and emits overall, band, segment, ranked, last-contact-month and prior-contact summaries.
3. Run `python build_powerbi.py` after regenerating the SQL export to rebuild the shipped Power BI definitions, then refresh in Desktop. The shipped layout and embedded data are reproducible from the script. Keep custom report edits in a copy if you plan to rebuild the shipped layout. The browser preview is a snapshot of the delivered release.

Use `data_dictionary.md` for field and KPI definitions, `quality_log.md` for the row flow and unknown counts, and `campaign_recommendation.pdf` for the proposed randomized follow-up test.

## Data attribution

Moro, S., Rita, P., & Cortez, P. (2014). *Bank Marketing* [Dataset]. UCI Machine Learning Repository. The original release notes are in `data/`. The downloader verifies the original CSV against its expected SHA-256, and the notebook regenerates the cleaned records. The tracked data exports are adaptations described in the notebook. [Dataset DOI](https://doi.org/10.24432/C5K306) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The original release also requests the following citation. Moro, S., Laureano, R., & Cortez, P. (2011). *Using Data Mining for Bank Direct Marketing: An Application of the CRISP-DM Methodology*. European Simulation and Modelling Conference, pp. 117–121. [Paper](https://hdl.handle.net/1822/14838)

## Licence

Code is under the [MIT licence](LICENSE). The source data keeps its own licence.
