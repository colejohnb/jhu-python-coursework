"""Inspect, clean, summarize, and visualize the Kaggle loan-default records."""

from pathlib import Path
import csv
import hashlib
import json
from zipfile import ZipFile
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
import plotly.express as px
import seaborn as sns

plt.switch_backend("Agg")

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
REPORTS = ROOT / "reports"
DATA = ROOT / "data" / "Loan_Default.csv"
AGE_ORDER = ["<25", "25-34", "35-44", "45-54", "55-64", "65-74", ">74", "Unknown"]
KNOWN_AGES = AGE_ORDER[:-1]
COLORS = ["#147d92", "#f0ad4e", "#233b53"]
TITLE = ("Which borrower characteristics are associated with loan defaults, "
         "and how does missing borrower information affect our conclusions?")


def load_data(path=DATA):
    """Validate the observed schema and retain unknowns without imputing outcomes."""
    raw = pd.read_csv(path, keep_default_na=False, na_values=[""])
    required = {"ID", "Status", "age", "loan_amount", "term", "Region"}
    if not required.issubset(raw.columns):
        raise ValueError(f"Missing required columns: {required - set(raw.columns)}")
    if raw["Status"].isna().any() or not raw["Status"].isin([0, 1]).all():
        raise ValueError("Status must contain only observed binary outcomes 0 and 1")
    if raw["ID"].duplicated().any():
        raise ValueError("Duplicate IDs require review before analysis")
    clean = raw.copy()
    clean["age"] = clean["age"].fillna("Unknown")
    clean["Region"] = clean["Region"].fillna("Unknown").str.title()
    if (clean["loan_amount"] <= 0).any() or clean["loan_amount"].isna().any():
        raise ValueError("Loan amount must be positive and observed")
    clean["amount_band"], edges = pd.qcut(
        clean["loan_amount"], 4, labels=["Q1", "Q2", "Q3", "Q4"], retbins=True
    )
    clean["term_band"] = pd.cut(
        clean["term"], [0, 180, 359, np.inf],
        labels=["≤180 months", "181–359 months", "≥360 months"]
    ).cat.add_categories("Unknown").fillna("Unknown")
    clean["age"] = pd.Categorical(clean["age"], categories=AGE_ORDER, ordered=True)
    if clean["age"].isna().any():
        raise ValueError("Unrecognized age category requires review")
    return raw, clean, edges


def summarize(data, columns):
    """Calculate denominators, observed rates, and 95% Wilson score intervals."""
    result = data.groupby(columns, observed=True, dropna=False)["Status"].agg(
        n="size", defaults="sum", rate="mean"
    ).reset_index()
    size, rate = result["n"], result["rate"]
    denominator = 1 + 1.96**2 / size
    center = (rate + 1.96**2 / (2 * size)) / denominator
    radius = 1.96 * np.sqrt(rate * (1 - rate) / size + 1.96**2 / (4 * size**2))
    radius = radius / denominator
    result["lower"] = center - radius
    result["upper"] = center + radius
    return result


def investigate_missingness(raw, clean):
    """Audit every original column by outcome and verify the raw blank-age cohort."""
    missing = raw.isna()
    audit = pd.DataFrame({"missing_n": missing.sum(),
                          "missing_default_n": missing.loc[raw["Status"].eq(1)].sum(),
                          "missing_nondefault_n": missing.loc[raw["Status"].eq(0)].sum(),
                          "missing_pct_default": missing.loc[raw["Status"].eq(1)].mean() * 100,
                          "missing_pct_nondefault": missing.loc[raw["Status"].eq(0)].mean()
                          * 100})
    audit["missingness_gap_pp"] = audit["missing_pct_default"] - audit["missing_pct_nondefault"]
    audit["default_rate_if_missing_pct"] = audit["missing_default_n"].div(
        audit["missing_n"].replace(0, np.nan)) * 100
    audit["default_rate_if_present_pct"] = (raw["Status"].sum() - audit["missing_default_n"]).div(
        len(raw) - audit["missing_n"]) * 100
    audit = audit.loc[audit["missingness_gap_pp"].abs().sort_values(ascending=False).index]
    audit.to_csv(REPORTS / "missingness_by_status.csv", index_label="column")
    with DATA.open(encoding="utf-8", newline="") as source:
        blank_ids = [int(row["ID"]) for row in csv.DictReader(source) if not row["age"].strip()]
    if set(blank_ids) != set(raw.loc[raw["age"].isna(), "ID"]):
        raise ValueError("CSV blank-age rows disagree with Pandas missing-age rows")
    cohort = raw.loc[raw["age"].isna()]
    checksum = hashlib.sha256(DATA.read_bytes()).hexdigest()
    if checksum != json.loads((ROOT / "data" / "source.json").read_text())["csv_sha256"]:
        raise ValueError("Raw CSV checksum differs from the recorded Kaggle source")
    archive_match = None
    if (ROOT / "data" / "loan-default-dataset.zip").exists():
        with ZipFile(ROOT / "data" / "loan-default-dataset.zip") as archive:
            archive_match = hashlib.sha256(archive.read(DATA.name)).hexdigest() == checksum
        if not archive_match:
            raise ValueError("CSV differs from the downloaded Kaggle archive")
    findings = {"raw_blank_age_n": len(blank_ids), "raw_blank_age_ids": blank_ids,
                "raw_blank_age_defaults": int(cohort["Status"].sum()),
                "csv_sha256": checksum, "downloaded_archive_matches_csv": archive_match,
                "cleaning_preserves_ids_and_status": raw[["ID", "Status"]].equals(
                    clean[["ID", "Status"]]),
                "cohort_missing_counts": cohort.isna().sum().astype(int).to_dict(),
                "cohort_categories": {column: cohort[column].value_counts().to_dict()
                                      for column in ["Gender", "credit_type", "Region",
                                                     "submission_of_application"]},
                "cause": "Not identifiable from the released dataset; no processing history"}
    (REPORTS / "missing_age_investigation.json").write_text(
        json.dumps(findings, indent=2), encoding="utf-8")
    return audit


def sensitivity_analysis(raw, clean):
    """Compare explicit exclusion rules without changing the primary dataset."""
    masks = {"All records": raw["Status"].notna(), "Age observed": raw["age"].notna(),
             "Borrower fields observed": raw[["age", "income", "dtir1", "Credit_Score"]]
             .notna().all(axis=1), "All original fields observed": raw.notna().all(axis=1)}
    results, ages = [], []
    for scenario, mask in masks.items():
        subset = clean.loc[mask]
        results.append({"scenario": scenario, "n": len(subset),
                        "excluded_n": int((~mask).sum()),
                        "defaults": int(subset["Status"].sum()),
                        "rate_pct": subset["Status"].mean() * 100,
                        "change_pp": (subset["Status"].mean() - raw["Status"].mean()) * 100})
        age_rates = summarize(subset.loc[subset["age"].ne("Unknown")], ["age"])
        ages.append(age_rates.assign(scenario=scenario))
    pd.DataFrame(results).to_csv(REPORTS / "exclusion_sensitivity.csv", index=False)
    pd.concat(ages, ignore_index=True).to_csv(REPORTS / "age_sensitivity.csv", index=False)


def inspect_data(raw, clean, edges):
    """Write reproducible schema, missingness, distributions, and analysis tables."""
    REPORTS.mkdir(exist_ok=True)
    missing = pd.DataFrame({"dtype": raw.dtypes.astype(str), "missing": raw.isna().sum(),
                            "missing_pct": raw.isna().mean() * 100,
                            "unique": raw.nunique()})
    missing.to_csv(REPORTS / "column_audit.csv", index_label="column")
    raw.describe().to_csv(REPORTS / "numeric_distributions.csv")
    categorical = {column: raw[column].astype(object).where(
        raw[column].notna(), "Unknown").value_counts().to_dict()
                   for column in raw if raw[column].nunique() < 40}
    (REPORTS / "categorical_distributions.json").write_text(
        json.dumps(categorical, indent=2, default=int), encoding="utf-8"
    )
    for name, columns in {"age": ["age"], "loan_terms": ["amount_band", "term_band"],
                          "interactive": ["Region", "age", "amount_band"]}.items():
        summarize(clean, columns).to_csv(REPORTS / f"{name}_rates.csv", index=False)
    for column in ["rate_of_interest", "LTV", "income", "dtir1"]:
        pd.crosstab(raw["Status"], raw[column].isna()).to_csv(
            REPORTS / f"{column}_missing_by_status.csv"
        )
    investigate_missingness(raw, clean)
    sensitivity_analysis(raw, clean)
    summary = {"records": len(raw), "columns": len(raw.columns),
               "defaults": int(raw["Status"].sum()), "rate": float(raw["Status"].mean()),
               "year": sorted(raw["year"].unique().tolist()),
               "duplicate_rows": int(raw.duplicated().sum()),
               "excluded_rows": 0, "age_chart_excluded_rows": int(raw["age"].isna().sum()),
               "heatmap_excluded_missing_terms": int(raw["term"].isna().sum()),
               "loan_amount_quartile_edges": edges.tolist()}
    (REPORTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def plot_segments(data):
    """Save a Seaborn bar chart with honest zero baseline and Wilson intervals."""
    rates = summarize(data.loc[data["age"].ne("Unknown")], ["age"])
    fig, axis = plt.subplots(figsize=(11, 4.5), layout="constrained")
    sns.barplot(data=rates, x="age", y="rate", color=COLORS[0],
                errorbar=None, order=KNOWN_AGES, ax=axis)
    axis.errorbar(np.arange(len(rates)), rates["rate"],
                  yerr=[rates["rate"] - rates["lower"], rates["upper"] - rates["rate"]],
                  fmt="none", color=COLORS[2], capsize=4)
    overall = data["Status"].mean()
    axis.axhline(overall, color="#a76812", linestyle="--", label=f"Overall: {overall:.1%}")
    missing = data.loc[data["age"].eq("Unknown")]
    axis.text(.98, .97, f"Blank age: {len(missing):,} records (outside age comparison)\n"
              f"{int(missing['Status'].sum()):,} defaults "
              f"({missing['Status'].mean():.0%}) · raw-data blanks",
              transform=axis.transAxes, ha="right", va="top", fontsize=9, color="#506579",
              bbox={"facecolor": "#edf3f6", "edgecolor": "none", "pad": 5})
    for index, row in rates.iterrows():
        axis.text(index, row["upper"] + .012, f"{row['rate']:.1%}\nn={row['n']:,}",
                  ha="center", fontsize=9,
                  bbox={"facecolor": "white", "edgecolor": "none", "pad": 1, "alpha": .9})
    axis.set(title="01  |  Observed default rates differ across age groups",
             xlabel="Borrower age group (years; known ages only)",
             ylabel="Default rate", ylim=(0, .43))
    axis.set_yticks(np.arange(0, .41, .1))
    axis.yaxis.set_major_formatter(PercentFormatter(1))
    axis.legend(loc="upper left", frameon=False)
    sns.despine(ax=axis)
    fig.savefig(ASSETS / "borrower_segments.png", dpi=160)
    plt.close(fig)


def plot_loan_characteristics(data):
    """Save rates and denominators across amount quartiles and term bands."""
    rates = summarize(data, ["amount_band", "term_band"])
    terms = ["≤180 months", "181–359 months", "≥360 months"]
    values = rates.pivot(index="term_band", columns="amount_band", values="rate")
    counts = rates.pivot(index="term_band", columns="amount_band", values="n")
    values, counts = values.reindex(terms), counts.reindex(terms)
    labels = values.copy().astype(object)
    for row in values.index:
        for column in values.columns:
            count = counts.loc[row, column]
            labels.loc[row, column] = (f"{values.loc[row, column]:.1%}\nn={int(count):,}"
                                       if pd.notna(count) and count >= 100 else "n<100")
    fig, axis = plt.subplots(figsize=(11, 4.5), layout="constrained")
    sns.heatmap(values * 100, annot=labels, fmt="", cmap="YlGnBu", vmin=0, vmax=100,
                mask=counts.lt(100) | counts.isna(), linewidths=2, ax=axis,
                cbar_kws={"label": "Default rate (%)", "ticks": [0, 25, 50, 75, 100]})
    axis.set(title="02  |  Loan amount and term show different default patterns",
             xlabel="Loan amount quartile (Q1 lowest → Q4 highest)", ylabel="Loan term")
    axis.tick_params(axis="y", rotation=0)
    fig.savefig(ASSETS / "loan_characteristics.png", dpi=160)
    plt.close(fig)


def risk_figure(data, region="All regions"):
    """Build an interactive age × amount bubble chart, optionally by region."""
    subset = data if region == "All regions" else data.loc[data["Region"].eq(region)]
    rates = summarize(subset.loc[subset["age"].ne("Unknown")], ["age", "amount_band"])
    rates = rates.loc[rates["n"] >= 100].copy()
    rates["rate_pct"] = rates["rate"] * 100
    rates["lower_pct"], rates["upper_pct"] = rates["lower"] * 100, rates["upper"] * 100
    figure = px.scatter(
        rates, x="age", y="amount_band", color="rate_pct", size="n", size_max=48,
        color_continuous_scale="YlGnBu", range_color=[0, 100],
        category_orders={"age": KNOWN_AGES, "amount_band": ["Q1", "Q2", "Q3", "Q4"]},
        custom_data=["n", "defaults", "rate_pct", "lower_pct", "upper_pct"],
        labels={"age": "Borrower age group (years)", "amount_band": "Loan amount quartile",
                "rate_pct": "Default rate (%)"},
        title=f"03  |  Age × loan amount · {region}",
    )
    figure.update_traces(
        marker={"line": {"color": "#147d92", "width": 1}, "opacity": .95},
        hovertemplate=("<b>Age %{x} · loan amount %{y}</b><br>"
                       "Records: %{customdata[0]:,.0f} · Defaults: %{customdata[1]:,.0f}"
                       "<br><b>Observed default rate: %{customdata[2]:.2f}%</b>"
                       "<br>95% Wilson interval: %{customdata[3]:.2f}%–%{customdata[4]:.2f}%"
                       "<extra></extra>"))
    missing = subset.loc[subset["age"].eq("Unknown")]
    figure.add_annotation(text=f"Blank age: {len(missing):,} records · "
                          f"{int(missing['Status'].sum()):,} defaults · outside age comparison",
                          x=0, y=1.13, xref="paper", yref="paper", xanchor="left",
                          showarrow=False, font={"size": 11, "color": "#506579"})
    if rates.empty:
        figure.add_annotation(text="No groups meet the minimum of 100 records in this region",
                              x=.5, y=.5, xref="paper", yref="paper", showarrow=False)
    figure.update_layout(template="plotly_white", height=430, font={"family": "Arial"},
                         margin={"l": 70, "r": 35, "t": 95, "b": 60},
                         hoverlabel={"bgcolor": "white", "font_size": 13,
                                     "font_family": "Arial", "align": "left"},
                         coloraxis_colorbar={"ticksuffix": "%"})
    return figure


def generate():
    """Generate all submission artifacts from the unchanged source CSV."""
    ASSETS.mkdir(exist_ok=True)
    raw, clean, edges = load_data()
    summary = inspect_data(raw, clean, edges)
    sns.set_theme(style="whitegrid", font="DejaVu Sans", font_scale=1.0)
    plot_segments(clean)
    plot_loan_characteristics(clean)
    figure = risk_figure(clean)
    regions = ["All regions"] + sorted(clean["Region"].unique())
    buttons = []
    for index, region in enumerate(regions):
        region_figure = risk_figure(clean, region)
        if index:
            trace = region_figure.data[0]
            trace.visible = False
            figure.add_trace(trace)
        buttons.append({"label": region, "method": "update", "args": [
            {"visible": [position == index for position in range(len(regions))]},
            {"title.text": f"03  |  Age × loan amount · {region}",
             "annotations": list(region_figure.layout.annotations)}]})
    figure.update_layout(updatemenus=[{"buttons": buttons, "x": 1, "y": 1.22}])
    figure.write_html(ASSETS / "interactive_risk.html", include_plotlyjs=True,
                      config={"displaylogo": False}, full_html=True)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    generate()
