# Module 9 — Grad Café program clustering

`kmeans.py` groups similar graduate-program names using TF-IDF, centered PCA,
and K-Means, then compares range-filtered GRE scores in selected Computer
Science-like and Philosophy-like clusters. All results derive from the dataset.

## Installation and execution

Python 3.10+ is required. From the repository root (`jhu_software_concepts/`):

```sh
python3 -m venv /tmp/module9-venv
source /tmp/module9-venv/bin/activate
pip install 'numpy>=1.26' 'pandas>=2.2' 'scikit-learn>=1.5' \
  'scipy>=1.14' 'matplotlib>=3.9' 'threadpoolctl>=3.5' pylint pillow
MPLCONFIGDIR=/tmp/module9-matplotlib python module_9/kmeans.py
PYLINTHOME=/tmp/module9-pylint pylint module_9/kmeans.py
```

Input and output paths resolve relative to the script, regardless of the working
directory. An alternative input/output location can be supplied explicitly:

```sh
python module_9/kmeans.py --data /path/to/cleaned_gradcafe.json --output /path/to/results
```

## Data source and preparation

The default input is `module_8/cleaned_gradcafe.json` from the repository root.
It reuses Module 8's cleaned export and numeric recovery from labeled original
metadata; no cloud access or notebook execution is needed. All remaining degree
types are included, without restoring records previously excluded by Module 8.
The input file is never overwritten.

Program whitespace is normalized and missing/blank/literal missing-token names
are removed. Combined `Program, University` fields are split at the first comma
when a university is absent. Existing separate university fields take precedence,
preserving genuine commas within program names. All universities are already
supplied in this dataset, so no additional splits or row deletions are needed.

## Clustering methodology

TF-IDF uses lowercased, accent-normalized word unigrams, including single-letter
tokens. It is fitted on all cleaned rows, retaining observed program frequencies.
Initial centered PCA uses two components, followed by K-Means with 50 clusters.
Expanded PCA uses **75 components** to preserve substantially more variation
while providing a compact representation: it retains **82.49%** of variance,
compared with **12.08%** for two components. Both use the sparse ARPACK solver.

The elbow analysis evaluates every k from 1 through 100 on the same 75 components.
All K-Means fits use `max_iter=100`, `n_init=5`, and Lloyd's algorithm. PCA,
K-Means, and the 100-row sample use `random_state=42`; numerical threads are
limited to one. Cluster IDs may differ between library versions.

The elbow curve flattens gradually without a single decisive bend. **85 clusters**
retain useful program-family detail at inertia **1,437.78**, versus 22,997.38 at
k=1 and 1,140.61 at k=100. Moving from 85 to 100 reduces inertia by only 1.29%
of the k=1 value, although it is 20.67% of the remaining k=85 inertia. Thus 85 is
a practical resolution choice rather than a uniquely established optimum.
Seven small local inertia increases reflect independent finite-restart fits;
measured values are retained without smoothing.

A case-insensitive regex identifies `computer science` or standalone `CS`, and
another identifies `philosophy`. Each subject's selected cluster contains the
most matching rows; ties use the smallest ID. Analysis uses the entire selected
cluster, including rows that do not match the regex.

## Dataset and cluster results

The input has **28,818 rows × 31 columns** and **2,956 unique program names**.
TF-IDF is a **28,818 × 1,356 SciPy CSR matrix**, with no zero-feature rows.
PCA shapes are **28,818 × 2** and **28,818 × 75**. The final DataFrame has
**28,818 × 34** fields: source columns plus source row, initial label, final label.

CS-like cluster **4** contains **1,628** rows, dominated by `Computer Science`
(1,587) and `Computer Science and Engineering` (35). Regex precision is 99.82%
and recall 95.70%. Philosophy cluster **2** contains **1,175** rows: `Philosophy`
(1,171) and `philosophy` (4), with 100% precision and 97.11% recall.
These lexical diagnostics do not establish a validated discipline taxonomy.

## GRE plot filtering and interpretation

GRE plots retain only plausible **combined scores of 260–340 points**; GRE V
plots retain only plausible **verbal scores of 130–170 points**, inclusively.
Each figure uses two separate axes, labels the accepted ranges and valid sample
sizes, and displays exclusion counts. All original scores remain in the source
and clustered datasets. Missing scores are not imputed, and no scores are rescaled.

The following statistics describe only the plotted observations. Excluded totals
include missing and out-of-range values; neither selected cluster has additional
nonnumeric or nonfinite values. GRE and verbal samples are not necessarily paired.

| Cluster | Field | Valid n | Missing | Outside range | Excluded total | Min–max | Median | Q1–Q3 |
|---|---|---:|---:|---:|---:|---|---:|---|
| Computer Science | GRE | 120 | 1452 | 56 | 1508 | 300–339 | 327 | 321–329 |
| Computer Science | GRE V | 146 | 1482 | 0 | 1482 | 139–170 | 160 | 155–164 |
| Philosophy | GRE | 29 | 1138 | 8 | 1146 | 319–339 | 327 | 327–339 |
| Philosophy | GRE V | 37 | 1137 | 1 | 1138 | 158–170 | 166 | 163–169 |

All ranges and summary values above are score points. CS excludes 56 apparent
component-scale GRE reports (130–170); Philosophy excludes seven such reports
and one implausible GRE value of 4. Philosophy also excludes a verbal score of 4.
Both 4s occur in source row 11723's original metadata. These values are preserved
for investigation, not silently converted to combined scores.

Philosophy's filtered verbal median is higher than CS's, but the small Philosophy
sample and extensive missingness prevent a population-level conclusion. Filtering
removes incompatible ranges from each boxplot; a plausible number alone does not
verify its definition. Further cleaning should check original labels, test version,
and whether GRE denotes a component or combined score. Program overlap, imperfect
lexical clusters, voluntary reporting, and missing scores remain limitations.

## Outputs and verification

| Required PNG | Contents |
|---|---|
| `initial_cluster.png` | Two-component PCA scatter with 50 initial clusters |
| `clustered_dataFrame.png` | Exact 100-row sample in a landscape 2 × 2 grid of 25-row panels, with wrapped names and initial labels |
| `elbow.png` | Inertia for k=1–100 on 75 PCA components; selected k=85 marked |
| `computer_science.png` | Range-filtered GRE and verbal boxplots for CS-like cluster 4 |
| `philosophy.png` | Range-filtered GRE and verbal boxplots for Philosophy cluster 2 |

Supporting files include `cluster_sample.csv`, the complete `clustered_data.json`,
`cluster_profiles.csv`, `elbow_values.csv`, and `results.json` (raw score audits,
filtered statistics, exclusion reasons, dimensions, and input SHA-256).
`validation.json` records checks; `pylint.txt` records **10.00/10**, without disabled
checks. Full execution verifies readable PNGs, the unchanged exact 100-row sample,
unchanged PCA/clustering results, and unchanged Module 8 code and data.
