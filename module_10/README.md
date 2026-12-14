# Module 10 — Loan Default Dashboard

**Research question:** Which borrower characteristics are associated with loan defaults, and how does missing borrower information affect our conclusions?

## Dataset and preparation

The professor-preapproved [Kaggle Loan Default Dataset by Yasser H](https://www.kaggle.com/datasets/yasserh/loan-default-dataset) contains **148,670 loan records and 34 columns**, all from 2019. The recorded target is interpreted as `Status = 1` for default and `0` for non-default: **36,639 defaults (24.64%)**. The original CSV is unchanged; [source metadata](data/source.json) preserves the download URL, CC0 license, version, and checksum.

`visualization.py` uses Pandas to inspect schema, distributions, missingness, and duplicates before analysis. It validates binary outcomes, unique IDs, and positive loan amounts; standardizes region capitalization; and preserves literal codes such as `NA`. No outcomes or continuous values are imputed, and no outliers or primary-analysis rows are removed.

Loan amount quartiles are computed over the full dataset and remain fixed across regional filters; ties produce unequal counts. Term bands are ≤180, 181–359, and ≥360 months. Default rates are defaults divided by group size, with denominators displayed and 95% Wilson intervals on age bars and interactive tooltips. The age charts exclude 200 blank-age records and annotate them separately; the heatmap excludes 41 blank-term records. Heatmap and bubble cells below 100 records are hidden, while complete counts remain in the reports and overall metrics. Source currency units are unspecified.

## Visualizations and findings

**1. Seaborn — Default rates by age**

![Default rates by known borrower age, with counts and Wilson intervals](assets/borrower_segments.png)

Among known ages, borrowers over 74 have **30.01%** recorded defaults versus **22.19%** at ages 25–34, a **7.81 percentage-point** difference. Borrowers under 25 have **28.95%**. Blank age is a data-quality annotation, not a demographic segment; the dashed reference uses all records.

**2. Seaborn — Loan amount and term**

![Default rates and sample sizes by loan amount quartile and term](assets/loan_characteristics.png)

Among 360-month loans, defaults decrease from **30.18% in Q1** to **21.37% in Q4**. This pattern is not universal: among 181–359-month loans, Q4 has **33.19%**, close to Q1's **32.82%**. Loan amount alone does not describe the observed differences.

**3. Plotly — Interactive borrower segmentation**

[Open the self-contained interactive chart](assets/interactive_risk.html), also embedded in the Dash application. Age and amount define groups, color shows default rate on a fixed 0–100% scale, and bubble area shows counts within the selected region; use hover counts for comparisons across filters. Ages 25–34 in Q4 have **19.05%** defaults overall and **16.67%** in North; Central ages 45–54 in Q1 have **39.09%**. North-East has no cells reaching 100 records and displays an explicit message.

## Missing information and interpretation

The **200 blank ages are present in the raw download**, independently verified against CSV cells and the source checksum; cleaning preserves IDs and outcomes. All 200 are labeled defaults and also lack income and debt-to-income ratio. Excluding them lowers the overall rate from **24.64% to 24.54%**, leaving every known-age comparison unchanged.

Across all original fields, missingness is compared between outcome classes and ranked by the absolute percentage-point gap. Interest-rate spread is missing for **100% of defaults and 0% of non-defaults**; deleting every incomplete record therefore removes **all defaults**. Missing income instead accompanies a lower observed default rate, so missingness is not uniformly associated with higher defaults. Collection, reporting, preprocessing, or label conventions could explain these patterns; the released data cannot establish their cause.

Detailed [missingness results](reports/missingness_by_status.csv), [raw-age investigation](reports/missing_age_investigation.json), [exclusion sensitivity](reports/exclusion_sensitivity.csv), and [supporting reports](reports/) preserve the full audit and alternative exclusion rules.

**Conclusion:** Recorded defaults vary across borrower and loan groupings, but missing-data selection can substantially change the apparent risk profile. These unadjusted associations establish neither causal effects nor individual predictions. Uncertain provenance, sampling, outcome timing, repeated borrowers, and coverage of only 2019 prevent generalization to the U.S. lending population.

## Reproduction

From `module_10/`, using Python 3.10+:

```bash
python -m pip install -r requirements.txt
python visualization.py
python dashboard.py
```

Dashboard: **http://127.0.0.1:8050** · [Captured screenshot](dashboard.png). Optional browser-validation dependencies are in [requirements-dev.txt](requirements-dev.txt); `validate_dashboard.py` and detailed validation reports are retained.
