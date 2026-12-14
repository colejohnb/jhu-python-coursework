"""Module 11 MLflow tracking for program clustering and GRE diagnostics.

Reuse Module 8's cleaned export without executing or altering its notebook.
All analytical results and five figures are regenerated from the input data.
"""

import argparse
from contextlib import contextmanager
from importlib import import_module, metadata
import os
import platform
import tempfile
from types import SimpleNamespace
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
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits


import joblib
import mlflow
from mlflow.models import infer_signature
import mlflow.sklearn

plt.switch_backend("Agg")

SEED = 42
COMPONENTS = 75
FINAL_K = 25
HERE = Path(__file__).resolve().parent

TRACKING_URI = "http://localhost:8080"
EXPERIMENT_NAME = "Module 11 - GradCafe KMeans MLOps"
MODEL_NAME = "module11-gradcafe-kmeans"
PROJECT = "module11-gradcafe-kmeans"
ARTIFACT_NAME = "gradcafe-kmeans-pipeline"
RUN_NAME = "rubric-kmeans-k25-max500-pca75"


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
    frame = pd.read_json(path).rename(
        columns={"program": "Program", "university": "University", "gre": "GRE", "gre_v": "GRE V"}
    )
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
    report = {
        "input_shape": original_shape,
        "clean_rows": len(frame),
        "dropped_missing_program": original_shape[0] - len(frame),
        "split_combined_rows": int(combined.sum()),
        "unique_programs": int(frame["Program"].nunique()),
        "missing_universities": int(frame["University"].isna().sum()),
    }
    print(json.dumps(report, indent=2), flush=True)
    return frame, report


def fit_kmeans(features, count):
    """Use identical explicit settings in initial, elbow, and final models."""
    return KMeans(
        n_clusters=count, max_iter=500, n_init=5, random_state=SEED, algorithm="lloyd"
    ).fit(features)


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
    points = axis.scatter(
        features[:, 0],
        features[:, 1],
        c=model.labels_,
        cmap="turbo",
        s=9,
        alpha=0.55,
        vmin=-0.5,
        vmax=49.5,
    )
    figure.colorbar(points, ax=axis, label="Initial cluster ID (categorical)")
    axis.scatter(
        model.cluster_centers_[:, 0],
        model.cluster_centers_[:, 1],
        marker="x",
        c="black",
        s=22,
        label="50 K-Means centroids",
    )
    axis.set(
        title="Initial program clusters: 2-component PCA, k=50",
        xlabel="Principal component 1 (unitless TF-IDF projection)",
        ylabel="Principal component 2 (unitless TF-IDF projection)",
    )
    axis.legend()
    save_figure(figure, output, "initial_cluster.png")
    sample_table(frame, output)
    return {
        "shape": list(features.shape),
        "configuration": str(reducer),
        "inertia": float(model.inertia_),
        "iterations": int(model.n_iter_),
    }


def sample_table(frame, output):
    """Render a seeded 100-row sample with complete, wrapped program names."""
    sample = frame.sample(n=100, random_state=SEED).sort_values(
        ["initial_cluster", "Program", "University"]
    )
    sample = sample[["source_row", "Program", "University", "initial_cluster"]]
    sample.to_csv(output / "cluster_sample.csv", index=False)
    # Read panels left to right, then top to bottom, preserving sample order.
    figure, axes = plt.subplots(2, 2, figsize=(36, 22))
    for panel, axis in enumerate(axes.flat):
        render_sample_panel(axis, sample.iloc[panel * 25 : (panel + 1) * 25], panel)
    save_figure(figure, output, "clustered_dataFrame.png")


def render_sample_panel(axis, sample, panel):
    """Wrap every cell fully and allocate height according to its line count."""
    data = sample.copy().fillna("Missing")
    for column in ["Program", "University"]:
        data[column] = data[column].map(lambda value: textwrap.fill(str(value), 42))
    table = axis.table(
        cellText=data.values,
        colLabels=["Source row", "Program name", "University", "Initial cluster"],
        colWidths=[0.10, 0.38, 0.40, 0.12],
        bbox=[0, 0, 1, 1],
        cellLoc="left",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(14)
    weights = [1.9] + [
        max(str(row[1]).count("\n"), str(row[2]).count("\n")) + 1.9 for row in data.values
    ]
    for (row, _), cell in table.get_celld().items():
        cell.set_height(weights[row] / sum(weights))
        cell.set_edgecolor("#b8c5d1")
        cell.PAD = 0.06
        cell.set_facecolor("#edf3f8" if row % 2 else "white")
        if row == 0:
            cell.set_facecolor("#24476a")
            cell.set_text_props(color="white", weight="bold")
    axis.set(
        xticks=[],
        yticks=[],
        xlabel="Source record and program fields",
        ylabel=f"Sample rows {panel * 25 + 1}–{(panel + 1) * 25}",
    )
    axis.set_title(
        f"Program cluster sample · rows {panel * 25 + 1}–{(panel + 1) * 25}", fontsize=16, pad=12
    )
    axis.legend(
        handles=[Line2D([], [], color="#24476a", label="Initial cluster: k=50")],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.045),
        fontsize=11,
    )


def elbow_analysis(matrix, output):
    """Evaluate all k=1..100 on the same centered 75-component PCA features."""
    reducer = PCA(n_components=COMPONENTS, svd_solver="arpack", random_state=SEED)
    features = reducer.fit_transform(matrix)
    print(f"Expanded PCA: {reducer}; shape={features.shape}", flush=True)
    records = []
    for count in range(1, 101):
        model = fit_kmeans(features, count)
        records.append(
            {"k": count, "inertia": float(model.inertia_), "iterations": int(model.n_iter_)}
        )
        if count % 10 == 0:
            print(f"Elbow: completed k={count}; inertia={model.inertia_:.3f}", flush=True)
    curve = pd.DataFrame(records)
    curve.to_csv(output / "elbow_values.csv", index=False)
    figure, axis = plt.subplots(figsize=(10, 6))
    axis.plot(curve["k"], curve["inertia"], label="K-Means inertia (75-component PCA)")
    axis.axvline(
        FINAL_K,
        color="darkorange",
        linestyle="--",
        label=f"Assignment-consistent selection: k={FINAL_K}",
    )
    axis.set(
        title="Elbow analysis: program-name clustering",
        xlabel="Number of clusters k (clusters)",
        ylabel="Inertia (sum of squared PCA distances; unitless)",
    )
    axis.legend()
    axis.grid(alpha=0.25)
    save_figure(figure, output, "elbow.png")
    return (
        features,
        {
            "shape": list(features.shape),
            "configuration": str(reducer),
            "explained_variance_ratio": float(reducer.explained_variance_ratio_.sum()),
            "inertia_at_1": records[0]["inertia"],
            "inertia_at_selected_k": records[FINAL_K - 1]["inertia"],
            "inertia_at_100": records[99]["inertia"],
        },
        reducer,
    )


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
    return {
        "rows": len(series),
        "missing": int(series.isna().sum()),
        "nonnumeric": int((series.notna() & values.isna()).sum()),
        "nonfinite": int((values.notna() & ~np.isfinite(values)).sum()),
        "distribution": json.loads(finite.describe().to_json()),
        "130_to_170": int(finite.between(130, 170).sum()),
        "260_to_340": int(finite.between(260, 340).sum()),
        "outside_diagnostic_ranges": int((~plausible).sum()),
    }


def analyze_group(frame, name, pattern, output):
    """Choose the cluster with the most matching names; analyze its whole set."""
    matches = frame["Program"].str.contains(pattern, case=False, regex=True, na=False)
    counts = frame.loc[matches, "cluster"].value_counts().sort_index()
    if counts.empty:
        raise ValueError(f"No program matches for {name}")
    cluster = int(counts.idxmax())
    group = frame.loc[frame["cluster"].eq(cluster)]
    summaries = {
        column: score_summary(group[column], column == "GRE V") for column in ["GRE", "GRE V"]
    }
    plot_summaries = {
        column: filtered_scores(group[column], column == "GRE V")[1] for column in ["GRE", "GRE V"]
    }
    plot_group_scores(group, name, cluster, output)
    return {
        "cluster": cluster,
        "rows": len(group),
        "matching_rows": int(matches.sum()),
        "matching_rows_in_cluster": int(matches.loc[group.index].sum()),
        "match_precision": float(matches.loc[group.index].mean()),
        "match_recall": float(matches.loc[group.index].sum() / matches.sum()),
        "matching_cluster_counts": {str(key): int(value) for key, value in counts.items()},
        "top_programs": group["Program"].value_counts().head(15).to_dict(),
        "scores": summaries,
        "plotted_scores": plot_summaries,
    }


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
        "above_range": int((finite & values.gt(upper)).sum()),
    }
    summary = {
        "range": [lower, upper],
        "valid_n": len(selected),
        "excluded_total": len(series) - len(selected),
        "excluded": excluded,
        "distribution": json.loads(selected.describe().to_json()),
    }
    return selected, summary


def plot_group_scores(group, name, cluster, output):
    """Plot separate score scales with valid counts and explicit exclusions."""
    figure, axes = plt.subplots(1, 2, figsize=(12, 7))
    for axis, column in zip(axes, ["GRE", "GRE V"]):
        values, summary = filtered_scores(group[column], column == "GRE V")
        lower, upper = summary["range"]
        axis.boxplot(
            [values],
            tick_labels=[f"{column} (valid n={len(values):,})"],
            showmeans=True,
            medianprops={"color": "darkorange"},
        )
        axis.set(
            title=f"{column}: plausible {lower}–{upper} points",
            xlabel="Reported test field",
            ylabel="Score (points)",
            ylim=(lower - 3, upper + 3),
        )
        reasons = summary["excluded"]
        axis.text(
            0.02,
            0.97,
            f"Excluded: {summary['excluded_total']:,}\n"
            f"Missing: {reasons['missing']:,}\n"
            f"Outside {lower}–{upper}: "
            f"{reasons['below_range'] + reasons['above_range']:,}\n"
            f"Nonnumeric/nonfinite: {reasons['nonnumeric'] + reasons['nonfinite']}",
            transform=axis.transAxes,
            va="top",
            fontsize=9,
        )
        axis.legend(
            handles=[
                Line2D([], [], color="darkorange", label="Median"),
                Line2D([], [], marker="^", color="green", linestyle="None", label="Mean"),
                Line2D(
                    [],
                    [],
                    marker="o",
                    markerfacecolor="none",
                    color="black",
                    linestyle="None",
                    label="Beyond 1.5 × IQR",
                ),
            ],
            loc="lower right",
            fontsize=9,
        )
        axis.grid(axis="y", alpha=0.2)
    figure.suptitle(
        f"{name.replace('_', ' ').title()}-like cluster {cluster}: " "range-filtered scores",
        fontsize=15,
    )
    save_figure(figure, output, name + ".png")


def run(source, output, tracker=None):
    """Execute the complete pipeline and persist auditable, calculated results."""
    tracker = tracker or SimpleNamespace(
        log_training=log_mlflow_training, log_outputs=log_mlflow_outputs
    )
    output.mkdir(parents=True, exist_ok=True)
    frame, report = load_data(source)
    report["input_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
    vectorizer = TfidfVectorizer(
        lowercase=True, strip_accents="unicode", token_pattern=r"(?u)\b\w+\b", dtype=np.float64
    )
    matrix = vectorizer.fit_transform(frame["Program"])
    report["tfidf"] = {
        "shape": list(matrix.shape),
        "type": str(type(matrix)),
        "zero_feature_rows": int((matrix.getnnz(axis=1) == 0).sum()),
    }
    print(f"TF-IDF: shape={matrix.shape}; type={type(matrix)}", flush=True)
    report["initial_pca"] = initial_analysis(frame, matrix, output)
    features, report["expanded_pca"], reducer = elbow_analysis(matrix, output)
    final_model = fit_kmeans(features, FINAL_K)
    frame["cluster"] = final_model.labels_
    report["final_k"] = FINAL_K
    report["final_iterations"] = int(final_model.n_iter_)
    report["final_inertia"] = float(final_model.inertia_)
    report["tracking"] = tracker.log_training(
        final_model, features, report, Pipeline([("tfidf", vectorizer), ("pca", reducer)])
    )
    report["final_dataframe_shape"] = list(frame.shape)
    report["global_scores"] = {
        column: score_summary(frame[column], column == "GRE V") for column in ["GRE", "GRE V"]
    }
    report["groups"] = {
        "computer_science": analyze_group(
            frame, "computer_science", r"\bcomputer\s+science\b|^cs$", output
        ),
        "philosophy": analyze_group(frame, "philosophy", r"\bphilosophy\b", output),
    }
    # Keep the original export intact; this copy preserves every source column.
    frame.to_json(output / "clustered_data.json", orient="records", indent=2)
    profiles = frame.groupby(["cluster", "Program"]).size().rename("rows").reset_index()
    profiles.sort_values(["cluster", "rows", "Program"], ascending=[True, False, True]).to_csv(
        output / "cluster_profiles.csv", index=False
    )
    (output / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    tracker.log_outputs(output)
    print(json.dumps(report, indent=2, allow_nan=False), flush=True)
    return frame, report


def log_mlflow_outputs(output):
    """Upload calculated analysis artifacts to the active MLflow run."""
    for artifact in output.iterdir():
        if artifact.is_file():
            mlflow.log_artifact(str(artifact), artifact_path="analysis")


def configure_mlflow_tracking():
    """Use the assignment's local server and a dedicated experiment."""
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_registry_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)


def reproduction_metadata(preprocessing, report):
    """Capture fitted preprocessing configuration, data identity, and runtime."""
    return {
        "dataset_sha256": report["input_sha256"],
        "dataset_default": "module_8/cleaned_gradcafe.json",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {item.metadata["Name"]: item.version for item in metadata.distributions()},
        "preprocessing": preprocessing.get_params(deep=True),
        "text_cleaning": {
            "whitespace": "collapse and strip",
            "missing_tokens": ["", "none", "null", "nan", "<na>"],
            "missing_program": "drop row",
            "combined_program_university": "split once only if university absent",
            "features": "Program only; no GRE or university features",
            "fit_scope": "all cleaned rows; duplicates retained",
        },
        "numerical_threads": 1,
        "input_shape": report["input_shape"],
        "tfidf": report["tfidf"],
        "pca": report["expanded_pca"],
    }


def log_mlflow_reproduction(preprocessing, report):
    """Persist preprocessing objects, configuration, source, and dependencies."""
    runtime = HERE / ".runtime"
    runtime.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=runtime) as temporary:
        destination = Path(temporary)
        joblib.dump(preprocessing, destination / "preprocessing.joblib")
        (destination / "reproduction.json").write_text(
            json.dumps(reproduction_metadata(preprocessing, report), indent=2, default=str) + "\n"
        )
        mlflow.log_artifacts(temporary, artifact_path="reproduction")
    for filename in ["kmeans_mlops_pipeline.py", "requirements.txt"]:
        mlflow.log_artifact(str(HERE / filename), artifact_path="source")


def verify_mlflow_model(model_uri, example, expected):
    """Check the persisted native model and signature-enforcing pyfunc flavor."""
    restored = mlflow.sklearn.load_model(model_uri)
    generic = mlflow.pyfunc.load_model(model_uri)
    np.testing.assert_array_equal(restored.predict(example), expected)
    np.testing.assert_array_equal(generic.predict(example), expected)
    return {
        "native_predictions_match": True,
        "pyfunc_predictions_match": True,
        "prediction_rows": len(example),
        "input_components": example.shape[1],
    }


def log_mlflow_training(model, features, report, preprocessing):
    """Log the fitted final KMeans and verify its registered model version."""
    mlflow.log_params(
        {
            **model.get_params(),
            "pca_components": 75,
            "pca_svd_solver": "arpack",
            "pca_random_state": 42,
            "feature_column": "Program",
            "tfidf_lowercase": True,
            "tfidf_strip_accents": "unicode",
            "tfidf_token_pattern": preprocessing.named_steps["tfidf"].token_pattern,
            "dataset_sha256": report["input_sha256"],
        }
    )
    mlflow.log_metrics(
        {
            "inertia": float(model.inertia_),
            "n_iter": int(model.n_iter_),
            "pca_explained_variance_ratio": report["expanded_pca"]["explained_variance_ratio"],
            "training_rows": features.shape[0],
            "tfidf_features": report["tfidf"]["shape"][1],
        }
    )
    mlflow.set_tags(
        {
            "course": "JHU 605.256",
            "module": "11",
            "dataset_sha256": report["input_sha256"],
            "model_input": "float64 array of 75 PCA coordinates",
            "evaluation": "training inertia; no ground-truth labels",
        }
    )
    log_mlflow_reproduction(preprocessing, report)
    example = features[:5].copy()
    expected = model.predict(example)
    model_info = mlflow.sklearn.log_model(
        model,
        name="kmeans_model",
        registered_model_name=MODEL_NAME,
        signature=infer_signature(example, expected),
        input_example=example,
        pip_requirements=str(HERE / "requirements.txt"),
    )
    registered_uri = f"models:/{MODEL_NAME}/{model_info.registered_model_version}"
    validation = verify_mlflow_model(registered_uri, example, expected)
    mlflow.log_dict(validation, "verification/model_roundtrip.json")
    return {
        "tracking_uri": TRACKING_URI,
        "experiment_name": EXPERIMENT_NAME,
        "experiment_id": mlflow.active_run().info.experiment_id,
        "run_id": mlflow.active_run().info.run_id,
        "model_uri": model_info.model_uri,
        "registered_model_uri": registered_uri,
        "artifact_uri": mlflow.active_run().info.artifact_uri,
        "validation": validation,
    }


def start_wandb_run():
    """Use supported authentication and keep generated state within Module 11."""
    wandb = import_module("wandb")
    runtime = HERE / ".runtime/wandb"
    runtime.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("WANDB_CACHE_DIR", str(HERE / ".runtime/wandb-cache"))
    os.environ.setdefault("WANDB_DATA_DIR", str(HERE / ".runtime/wandb-data"))
    if not wandb.login(prompt=False):
        raise RuntimeError("W&B authentication required: python -m wandb login --verify")
    return wandb.init(
        project=PROJECT,
        entity=os.getenv("WANDB_ENTITY"),
        mode="online",
        name=RUN_NAME,
        job_type="train",
        dir=str(runtime),
        tags=["module-11", "kmeans", "baseline"],
        settings=wandb.Settings(
            console="off",
            disable_git=True,
            save_code=False,
            x_disable_stats=True,
            x_disable_meta=True,
        ),
    )


def log_wandb_training(model, features, report, preprocessing):
    """Record the baseline and upload fitted text-to-cluster inference state."""
    wandb = import_module("wandb")
    parameters = {
        **model.get_params(),
        "pca_components": 75,
        "pca_svd_solver": "arpack",
        "pca_random_state": 42,
        "feature_column": "Program",
        "tfidf_lowercase": True,
        "tfidf_strip_accents": "unicode",
        "tfidf_token_pattern": preprocessing.named_steps["tfidf"].token_pattern,
        "dataset_sha256": report["input_sha256"],
    }
    metrics = {
        "inertia": float(model.inertia_),
        "n_iter": int(model.n_iter_),
        "pca_explained_variance_ratio": report["expanded_pca"]["explained_variance_ratio"],
        "training_rows": features.shape[0],
        "tfidf_features": report["tfidf"]["shape"][1],
    }
    wandb.run.config.update(parameters)
    wandb.run.log(metrics)
    wandb.run.summary.update(metrics)
    artifact = wandb.Artifact(
        ARTIFACT_NAME,
        type="model",
        metadata=parameters,
        description="Fitted Program TF-IDF, centered PCA, and KMeans",
    )
    with tempfile.TemporaryDirectory(dir=HERE / ".runtime") as temporary:
        destination = Path(temporary)
        pipeline = Pipeline([*preprocessing.steps, ("kmeans", model)])
        joblib.dump(pipeline, destination / "pipeline.joblib")
        (destination / "reproduction.json").write_text(
            json.dumps(reproduction_metadata(preprocessing, report), indent=2, default=str) + "\n"
        )
        np.savez(
            destination / "input_example.npz",
            features=features[:5],
            predictions=model.predict(features[:5]),
        )
        artifact.add_dir(temporary)
        for filename in ["requirements.txt", "requirements-wandb.txt", "kmeans_mlops_pipeline.py"]:
            artifact.add_file(str(HERE / filename), name="source/" + filename)
        uploaded = wandb.run.log_artifact(artifact, aliases=["baseline", "latest"])
        uploaded.wait()
    return {
        "backend": "wandb",
        "project": PROJECT,
        "entity": wandb.run.entity,
        "run_id": wandb.run.id,
        "run_url": wandb.run.url,
        "artifact_name": uploaded.name,
        "artifact_version": uploaded.version,
        "artifact_qualified_name": uploaded.qualified_name,
    }


def log_wandb_outputs(output):
    """Attach calculated diagnostics without uploading original student records."""
    wandb = import_module("wandb")
    artifact = wandb.Artifact("gradcafe-kmeans-analysis", type="analysis")
    for path in output.iterdir():
        if path.is_file() and path.name != "clustered_data.json":
            artifact.add_file(str(path))
    wandb.run.log_artifact(artifact).wait()


@contextmanager
def tracking_session(backend):
    """Track shared training with exactly one selected backend."""
    if backend == "mlflow":
        configure_mlflow_tracking()
        with mlflow.start_run(run_name=RUN_NAME):
            yield SimpleNamespace(log_training=log_mlflow_training, log_outputs=log_mlflow_outputs)
    elif backend == "wandb":
        with start_wandb_run():
            yield SimpleNamespace(log_training=log_wandb_training, log_outputs=log_wandb_outputs)
    else:
        raise ValueError(f"Unsupported tracking backend: {backend}")


def main():
    """Parse paths and limit CPU threads for predictable, efficient execution."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data", type=Path, default=HERE.parent / "module_8" / "cleaned_gradcafe.json"
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--tracking-backend", choices=["mlflow", "wandb"], default="mlflow")
    arguments = parser.parse_args()
    output = arguments.output or (
        HERE / "outputs" if arguments.tracking_backend == "mlflow" else HERE / "outputs/wandb"
    )
    with tracking_session(arguments.tracking_backend) as tracker, threadpool_limits(limits=1):
        run(arguments.data.resolve(), output.resolve(), tracker)


if __name__ == "__main__":
    main()
