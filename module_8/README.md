# Module 8 — Data Preparation & Statistics

This folder contains the executed Grad Café notebook, analytical PDF, cleaned JSON, CSV tables, six screenshots of saved notebook outputs, and six Matplotlib plots.

## Reproduce the revised notebook

Install requirements.txt in a fresh Python 3.14 environment and open
module_8.ipynb in Jupyter. For this local run the kernel inherited
`MODULE8_SOURCE=local`, `MODULE8_LOCAL_SOURCE=../module_7/applicant_data_SM.json`
and `MODULE8_UPLOAD=0`. Restart and run all cells in order. The original
30,000-row Module 7 download is excluded from submission. Supply that file
from the original dataset or point MODULE8_LOCAL_SOURCE to its location.
Its SHA-256 is `6c0e95b53bbd4b8ce96f328bbb488308f5b650f97dc3f3b2d15b548145d2b38d`.
The revised Module 2 export already contains recovered scores and would
change the missingness audit.

Default S3 mode downloads example-coursework-bucket/applicant_data.json and uploads
module_8/cleaned_gradcafe.json after analysis. Override MODULE8_BUCKET to
use a different authorized bucket. The original cloud evidence used
jcole-jhu-python-m7. This revision used local data and mocked S3 checks.
The fresh export has 28,818 rows and matches the original cleaned JSON
byte for byte. Execution counts run from 1 through 12.

## Submission scope

Include the notebook, analytics.pdf, cleaned JSON, six output screenshots,
six plots, six CSVs, statistical_results.json, README and requirements.
The working package_submission.py allowlist excludes scripts, cached inputs,
manifests, verification logs and historical audit artifacts. Old archives and
cloud evidence describe earlier runs.

## Source repair and analytical decisions

The original Module 7 JSON contains 30,000 records, but only 13 populated structured GPAs and one populated GRE. Most records preserve labeled scores in the original first `raw_supplemental` metadata segment. The notebook recovers only missing fields from these explicit labels; comments and LLM-generated fields are never used for numeric recovery. `raw_df` and the raw missingness report preserve the source defect. `cleaning_audit.csv` records recovery and invalid-value counts.

The source already separates university and program. Degree `Masters` becomes `Master's`; unsupported degrees and missing programs are the only row deletion rules. Unknown nationality/outcomes become missing. `Wait listed` is standardized to `Waitlisted`. Numeric outliers are retained per the office-hours clarification. Decision years follow `term` exactly, even when implausible. Negative day differences remain in the data and map to Unknown speed. `date_added` is a report date, so these intervals are not application processing times. Season cutoffs are documented in notebook section 4. Local notebook execution is explicitly allowed in office hours.

Module 7 feedback supplied by the user identifies an IAM naming mismatch. Module 8 setup step 1 independently requires login as dailyWork-<your-initials>, hence dailyWork-JC here. Successful use of a SageMaker execution role does not prove that console login. Actual IAM user identity remains unverified. No exact bucket/instance name or new repository name is mandated in Module 8. Include the rubric-required cleaned JSON in both submissions while excluding the raw source.

## Targeted assessment corrections

The PDF leads with valid 0–4 GPA for accepted Master's applicants and explains the unfiltered comparison. The GRE audit documents distinct 130–170 and 260–340 clusters plus out-of-cluster values from original metadata; their definitions cannot be established per record. No conversions are made, and pooled results are descriptive of mixed reports. All negative intervals remain Unknown rather than being converted to positive durations. All six plots retain the assignment filters; scatter plots show NumPy fit lines and a mixed-definition note, the boxplot identifies mean/median, and the accepted-date histogram uses three-day edges.
