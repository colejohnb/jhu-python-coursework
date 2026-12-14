"""Reproducible Module 9 program clustering and reported GRE diagnostics.

Reuse Module 8's cleaned export without executing or altering its notebook.
All analytical results and five figures are regenerated from the input data.
"""

import argparse
import hashlib
import json
from pathlib import Path
import textwrap

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits

plt.switch_backend("Agg")

SEED = 42
COMPONENTS = 75
FINAL_K = 85
HERE = Path(__file__).resolve().parent


def normalize_text(series):
    """Reuse Module 8's whitespace rule; also recognize literal missing tokens."""
    result = series.astype("string").str.replace(r"\s+", " ", regex=True).str.strip()
    return result.mask(result.str.lower().isin(["", "none", "null", "nan", "<na>"]))


def load_data(path):
    """Load structured Module 8 fields, or split a combined field once.

    A populated University is authoritative: internal program commas are not
    institution separators in the Module 8 export. Missing universities permit
    the assignment's combined `Program, University` input convention.
    """
    frame = pd.read_json(path).rename(columns={
        "program": "Program", "university": "University",
        "gre": "GRE", "gre_v": "GRE V"})
    original_shape = list(frame.shape)
    frame.insert(0, "source_row", np.arange(len(frame)))
    frame["Program"] = normalize_text(frame["Program"])
    if "University" not in frame:
        frame["University"] = pd.Series(pd.NA, index=frame.index, dtype="string")
    frame["University"] = normalize_text(frame["University"])
    combined = frame["University"].isna() & frame["Program"].str.contains(",", na=False)
    pieces = frame.loc[combined, "Program"].str.split(",", n=1, expand=True)
    if not pieces.empty:
        frame.loc[combined, "Program"] = normalize_text(pieces[0])
        frame.loc[combined, "University"] = normalize_text(pieces[1])
    frame = frame.loc[frame["Program"].notna()].copy().reset_index(drop=True)
    report = {"input_shape": original_shape, "clean_rows": len(frame),
              "dropped_missing_program": original_shape[0] - len(frame),
              "split_combined_rows": int(combined.sum()),
              "unique_programs": int(frame["Program"].nunique()),
              "missing_universities": int(frame["University"].isna().sum())}
    print(json.dumps(report, indent=2), flush=True)
    return frame, report


def fit_kmeans(features, count):
    """Use identical explicit settings in initial, elbow, and final models."""
    return KMeans(n_clusters=count, max_iter=100, n_init=5,
                  random_state=SEED, algorithm="lloyd").fit(features)


def save_figure(figure, output, filename):
    """Save a readable independent PNG and release its Matplotlib resources."""
    figure.tight_layout()
    figure.savefig(output / filename, dpi=160, bbox_inches="tight")
    plt.close(figure)


def initial_analysis(frame, matrix, output):
    """Fit genuine centered PCA, cluster in two dimensions, and show 100 rows."""
    reducer = PCA(n_components=2, svd_solver="arpack", random_state=SEED)
    features = reducer.fit_transform(matrix)
    print(f"Initial PCA: {reducer}; shape={features.shape}", flush=True)
    model = fit_kmeans(features, 50)
    frame["initial_cluster"] = model.labels_
    figure, axis = plt.subplots(figsize=(11, 7))
    points = axis.scatter(features[:, 0], features[:, 1], c=model.labels_,
                          cmap="turbo", s=9, alpha=0.55, vmin=-0.5, vmax=49.5)
    figure.colorbar(points, ax=axis, label="Initial cluster ID (categorical)")
    axis.scatter(model.cluster_centers_[:, 0], model.cluster_centers_[:, 1],
                 marker="x", c="black", s=22, label="50 K-Means centroids")
    axis.set(title="Initial program clusters: 2-component PCA, k=50",
             xlabel="Principal component 1 (unitless TF-IDF projection)",
             ylabel="Principal component 2 (unitless TF-IDF projection)")
    axis.legend()
    save_figure(figure, output, "initial_cluster.png")
    sample_table(frame, output)
    return {"shape": list(features.shape), "configuration": str(reducer),
            "inertia": float(model.inertia_), "iterations": int(model.n_iter_)}


def sample_table(frame, output):
    """Render a seeded 100-row sample with complete, wrapped program names."""
    sample = frame.sample(n=100, random_state=SEED).sort_values(
        ["initial_cluster", "Program", "University"])
    sample = sample[["source_row", "Program", "University", "initial_cluster"]]
    sample.to_csv(output / "cluster_sample.csv", index=False)
    # Read panels left to right, then top to bottom, preserving sample order.
    figure, axes = plt.subplots(2, 2, figsize=(36, 22))
    for panel, axis in enumerate(axes.flat):
        render_sample_panel(axis, sample.iloc[panel * 25:(panel + 1) * 25], panel)
    save_figure(figure, output, "clustered_dataFrame.png")


def render_sample_panel(axis, sample, panel):
    """Wrap every cell fully and allocate height according to its line count."""
    data = sample.copy().fillna("Missing")
    for column in ["Program", "University"]:
        data[column] = data[column].map(lambda value: textwrap.fill(str(value), 42))
    table = axis.table(cellText=data.values, colLabels=[
        "Source row", "Program name", "University", "Initial cluster"],
        colWidths=[0.10, 0.38, 0.40, 0.12], bbox=[0, 0, 1, 1], cellLoc="left")
    table.auto_set_font_size(False)
    table.set_fontsize(14)
    weights = [1.9] + [max(str(row[1]).count("\n"), str(row[2]).count("\n"))
                       + 1.9 for row in data.values]
    for (row, _), cell in table.get_celld().items():
        cell.set_height(weights[row] / sum(weights))
        cell.set_edgecolor("#b8c5d1")
        cell.PAD = 0.06
        cell.set_facecolor("#edf3f8" if row % 2 else "white")
        if row == 0:
            cell.set_facecolor("#24476a")
            cell.set_text_props(color="white", weight="bold")
    axis.set(xticks=[], yticks=[], xlabel="Source record and program fields",
             ylabel=f"Sample rows {panel * 25 + 1}–{(panel + 1) * 25}")
    axis.set_title(f"Program cluster sample · rows {panel * 25 + 1}–{(panel + 1) * 25}",
                   fontsize=16, pad=12)
    axis.legend(handles=[Line2D([], [], color="#24476a", label="Initial cluster: k=50")],
                loc="upper center", bbox_to_anchor=(0.5, -0.045), fontsize=11)


def elbow_analysis(matrix, output):
    """Evaluate all k=1..100 on the same centered 75-component PCA features."""
    reducer = PCA(n_components=COMPONENTS, svd_solver="arpack", random_state=SEED)
    features = reducer.fit_transform(matrix)
    print(f"Expanded PCA: {reducer}; shape={features.shape}", flush=True)
    records = []
    for count in range(1, 101):
        model = fit_kmeans(features, count)
        records.append({"k": count, "inertia": float(model.inertia_),
                        "iterations": int(model.n_iter_)})
        if count % 10 == 0:
            print(f"Elbow: completed k={count}; inertia={model.inertia_:.3f}", flush=True)
    curve = pd.DataFrame(records)
    curve.to_csv(output / "elbow_values.csv", index=False)
    figure, axis = plt.subplots(figsize=(10, 6))
    axis.plot(curve["k"], curve["inertia"], label="K-Means inertia (75-component PCA)")
    axis.axvline(FINAL_K, color="darkorange", linestyle="--",
                 label=f"Assignment-consistent selection: k={FINAL_K}")
    axis.set(title="Elbow analysis: program-name clustering",
             xlabel="Number of clusters k (clusters)",
             ylabel="Inertia (sum of squared PCA distances; unitless)")
    axis.legend()
    axis.grid(alpha=0.25)
    save_figure(figure, output, "elbow.png")
    return features, {"shape": list(features.shape), "configuration": str(reducer),
                      "explained_variance_ratio": float(reducer.explained_variance_ratio_.sum()),
                      "inertia_at_1": records[0]["inertia"],
                      "inertia_at_85": records[84]["inertia"],
                      "inertia_at_100": records[99]["inertia"]}


def score_summary(series, verbal=False):
    """Audit numeric reports without imputing, censoring, or rescaling scores.

    These are diagnostic buckets, not validated per-record scale assignments.
    A GRE value could be a component, total, historical scale, or entry error.
    """
    values = pd.to_numeric(series, errors="coerce")
    finite = values[np.isfinite(values)]
    plausible = finite.between(130, 170)
    if not verbal:
        plausible |= finite.between(260, 340)
    return {"rows": len(series), "missing": int(series.isna().sum()),
            "nonnumeric": int((series.notna() & values.isna()).sum()),
            "nonfinite": int((values.notna() & ~np.isfinite(values)).sum()),
            "distribution": json.loads(finite.describe().to_json()),
            "130_to_170": int(finite.between(130, 170).sum()),
            "260_to_340": int(finite.between(260, 340).sum()),
            "outside_diagnostic_ranges": int((~plausible).sum())}


def analyze_group(frame, name, pattern, output):
    """Choose the cluster with the most matching names; analyze its whole set."""
    matches = frame["Program"].str.contains(pattern, case=False, regex=True, na=False)
    counts = frame.loc[matches, "cluster"].value_counts().sort_index()
    if counts.empty:
        raise ValueError(f"No program matches for {name}")
    cluster = int(counts.idxmax())
    group = frame.loc[frame["cluster"].eq(cluster)]
    summaries = {column: score_summary(group[column], column == "GRE V")
                 for column in ["GRE", "GRE V"]}
    plot_summaries = {column: filtered_scores(group[column], column == "GRE V")[1]
                      for column in ["GRE", "GRE V"]}
    plot_group_scores(group, name, cluster, output)
    return {"cluster": cluster, "rows": len(group), "matching_rows": int(matches.sum()),
            "matching_rows_in_cluster": int(matches.loc[group.index].sum()),
            "match_precision": float(matches.loc[group.index].mean()),
            "match_recall": float(matches.loc[group.index].sum() / matches.sum()),
            "matching_cluster_counts": {str(key): int(value) for key, value in counts.items()},
            "top_programs": group["Program"].value_counts().head(15).to_dict(),
            "scores": summaries, "plotted_scores": plot_summaries}


def filtered_scores(series, verbal=False):
    """Select plausible scores for display only, retaining exclusion reasons."""
    lower, upper = (130, 170) if verbal else (260, 340)
    values = pd.to_numeric(series, errors="coerce")
    finite = values.notna() & np.isfinite(values)
    selected = values[finite & values.between(lower, upper)]
    excluded = {
        "missing": int(series.isna().sum()),
        "nonnumeric": int((series.notna() & values.isna()).sum()),
        "nonfinite": int((values.notna() & ~np.isfinite(values)).sum()),
        "below_range": int((finite & values.lt(lower)).sum()),
        "above_range": int((finite & values.gt(upper)).sum())}
    summary = {"range": [lower, upper], "valid_n": len(selected),
               "excluded_total": len(series) - len(selected), "excluded": excluded,
               "distribution": json.loads(selected.describe().to_json())}
    return selected, summary


def plot_group_scores(group, name, cluster, output):
    """Plot separate score scales with valid counts and explicit exclusions."""
    figure, axes = plt.subplots(1, 2, figsize=(12, 7))
    for axis, column in zip(axes, ["GRE", "GRE V"]):
        values, summary = filtered_scores(group[column], column == "GRE V")
        lower, upper = summary["range"]
        axis.boxplot([values], tick_labels=[f"{column} (valid n={len(values):,})"],
                     showmeans=True, medianprops={"color": "darkorange"})
        axis.set(title=f"{column}: plausible {lower}–{upper} points",
                 xlabel="Reported test field", ylabel="Score (points)",
                 ylim=(lower - 3, upper + 3))
        reasons = summary["excluded"]
        axis.text(0.02, 0.97,
                  f"Excluded: {summary['excluded_total']:,}\n"
                  f"Missing: {reasons['missing']:,}\n"
                  f"Outside {lower}–{upper}: "
                  f"{reasons['below_range'] + reasons['above_range']:,}\n"
                  f"Nonnumeric/nonfinite: {reasons['nonnumeric'] + reasons['nonfinite']}",
                  transform=axis.transAxes, va="top", fontsize=9)
        axis.legend(handles=[
            Line2D([], [], color="darkorange", label="Median"),
            Line2D([], [], marker="^", color="green", linestyle="None", label="Mean"),
            Line2D([], [], marker="o", markerfacecolor="none", color="black",
                   linestyle="None", label="Beyond 1.5 × IQR")], loc="lower right", fontsize=9)
        axis.grid(axis="y", alpha=0.2)
    figure.suptitle(f"{name.replace('_', ' ').title()}-like cluster {cluster}: "
                   "range-filtered scores", fontsize=15)
    save_figure(figure, output, name + ".png")


def run(source, output):
    """Execute the complete pipeline and persist auditable, calculated results."""
    output.mkdir(parents=True, exist_ok=True)
    frame, report = load_data(source)
    report["input_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    vectorizer = TfidfVectorizer(lowercase=True, strip_accents="unicode",
                                 token_pattern=r"(?u)\b\w+\b", dtype=np.float64)
    matrix = vectorizer.fit_transform(frame["Program"])
    report["tfidf"] = {"shape": list(matrix.shape), "type": str(type(matrix)),
                       "zero_feature_rows": int((matrix.getnnz(axis=1) == 0).sum())}
    print(f"TF-IDF: shape={matrix.shape}; type={type(matrix)}", flush=True)
    report["initial_pca"] = initial_analysis(frame, matrix, output)
    features, report["expanded_pca"] = elbow_analysis(matrix, output)
    final_model = fit_kmeans(features, FINAL_K)
    frame["cluster"] = final_model.labels_
    report["final_k"] = FINAL_K
    report["final_iterations"] = int(final_model.n_iter_)
    report["final_inertia"] = float(final_model.inertia_)
    report["final_dataframe_shape"] = list(frame.shape)
    report["global_scores"] = {column: score_summary(frame[column], column == "GRE V")
                               for column in ["GRE", "GRE V"]}
    report["groups"] = {
        "computer_science": analyze_group(
            frame, "computer_science", r"\bcomputer\s+science\b|^cs$", output),
        "philosophy": analyze_group(frame, "philosophy", r"\bphilosophy\b", output)}
    # Keep the original export intact; this copy preserves every source column.
    frame.to_json(output / "clustered_data.json", orient="records", indent=2)
    profiles = frame.groupby(["cluster", "Program"]).size().rename("rows").reset_index()
    profiles.sort_values(["cluster", "rows", "Program"], ascending=[True, False, True]).to_csv(
        output / "cluster_profiles.csv", index=False)
    (output / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2, allow_nan=False), flush=True)
    return frame, report


def main():
    """Parse paths and limit CPU threads for predictable, efficient execution."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path,
                        default=HERE.parent / "module_8" / "cleaned_gradcafe.json")
    parser.add_argument("--output", type=Path, default=HERE)
    arguments = parser.parse_args()
    with threadpool_limits(limits=1):
        run(arguments.data.resolve(), arguments.output.resolve())


if __name__ == "__main__":
    main()
