"""Verify an existing online W&B run without creating or resuming training."""

import hashlib
import json
import os
from pathlib import Path

import joblib
import mlflow.sklearn
from mlflow.tracking import MlflowClient
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
import wandb

from kmeans_mlops_pipeline import load_data
from mlflow_tracking import HERE, TRACKING_URI


def check_records(recorded, baseline):
    """Compare persisted W&B configuration and metrics to the MLflow run."""
    assert recorded.state == "finished", recorded.state
    for key, value in baseline.data.params.items():
        assert str(recorded.config[key]) == value, key
    metrics = {key: recorded.summary[key] for key in baseline.data.metrics}
    for key, value in baseline.data.metrics.items():
        np.testing.assert_allclose(metrics[key], value, rtol=1e-12, atol=1e-10)
    assert recorded.config["n_clusters"] == 25
    assert recorded.config["max_iter"] == 500
    return metrics


def check_artifact(artifact, report):
    """Download committed inference state and compare all labels and scores."""
    assert artifact.state == "COMMITTED", artifact.state
    destination = Path(artifact.download(root=str(HERE / ".runtime/wandb-model-k25")))
    required = {"pipeline.joblib", "reproduction.json", "input_example.npz",
                "source/requirements.txt", "source/requirements-wandb.txt",
                "source/kmeans_mlops_pipeline.py"}
    assert required.issubset(artifact.manifest.entries)
    pipeline = joblib.load(destination / "pipeline.joblib")
    assert list(pipeline.named_steps) == ["tfidf", "pca", "kmeans"]
    reproduction = json.loads((destination / "reproduction.json").read_text())
    source = HERE.parent / "module_8/cleaned_gradcafe.json"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == reproduction["dataset_sha256"]
    assert reproduction["dataset_sha256"] == report["input_sha256"]
    frame, _ = load_data(source)
    features = pipeline[:-1].transform(frame["Program"])
    expected = pd.read_json(HERE / "outputs/clustered_data.json")["cluster"].to_numpy()
    np.testing.assert_array_equal(pipeline.predict(frame["Program"]), expected)
    baseline_model = mlflow.sklearn.load_model(report["tracking"]["registered_model_uri"])
    assert pipeline[-1].get_params() == baseline_model.get_params()
    np.testing.assert_array_equal(baseline_model.predict(features), expected)
    np.testing.assert_allclose(pipeline[-1].cluster_centers_, baseline_model.cluster_centers_)
    np.testing.assert_allclose(-pipeline[-1].score(features), report["final_inertia"], rtol=1e-12)
    assert pipeline[-1].n_iter_ == report["final_iterations"]
    assert pipeline.named_steps["pca"].n_components_ == 75
    assert features.shape == (28818, 75)
    assert len(pipeline.named_steps["tfidf"].vocabulary_) == 1356
    np.testing.assert_allclose(pipeline.named_steps["pca"].explained_variance_ratio_.sum(),
                               0.8249210357498196, rtol=1e-12)
    with np.load(destination / "input_example.npz") as example:
        np.testing.assert_array_equal(pipeline[-1].predict(example["features"]),
                                      example["predictions"])
    return {"prediction_rows": len(expected), "all_predictions_match_mlflow": True,
            "centroids_match_mlflow": True, "recomputed_inertia_matches": True,
            "input_example_predictions_match": True,
            "fitted_components": list(pipeline.named_steps),
            "dataset_sha256": reproduction["dataset_sha256"],
            "files": {name: hashlib.sha256((destination / name).read_bytes()).hexdigest()
                      for name in artifact.manifest.entries}}


def main():
    """Record independently retrieved SDK evidence for the existing run."""
    os.environ.setdefault("WANDB_CACHE_DIR", str(HERE / ".runtime/wandb-cache"))
    report = json.loads((HERE / "outputs/results.json").read_text())
    tracking = json.loads((HERE / "outputs/wandb/results.json").read_text())["tracking"]
    mlflow.set_tracking_uri(TRACKING_URI)
    baseline = MlflowClient().get_run(report["tracking"]["run_id"])
    assert baseline.info.status == "FINISHED"
    api = wandb.Api()
    recorded = api.run(f"{tracking['entity']}/{tracking['project']}/{tracking['run_id']}")
    artifact = api.artifact(tracking["artifact_qualified_name"], type="model")
    assert artifact.logged_by().id == recorded.id
    with threadpool_limits(limits=1):
        validation = {"run_id": recorded.id, "run_url": recorded.url,
                      "run_state": recorded.state, "project": tracking["project"],
                      "parameters": recorded.config, "metrics": check_records(recorded, baseline),
                      "mlflow_run_id": baseline.info.run_id,
                      "artifact_name": artifact.name, "artifact_version": artifact.version,
                      "artifact_url": artifact.url, "artifact_state": artifact.state,
                      "artifact_qualified_name": artifact.qualified_name,
                      **check_artifact(artifact, report)}
    for filename in ["elbow_values.csv", "cluster_sample.csv"]:
        pd.testing.assert_frame_equal(pd.read_csv(HERE / "outputs" / filename),
                                      pd.read_csv(HERE / "outputs/wandb" / filename))
    validation["elbow_and_sample_match_mlflow"] = True
    (HERE / "reports/wandb_validation.json").write_text(json.dumps(validation, indent=2) + "\n")
    print(json.dumps(validation, indent=2))


if __name__ == "__main__":
    main()
