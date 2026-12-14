"""Verify server records and inference independently of training execution."""

import hashlib
import json
import tempfile

import joblib
import mlflow
from mlflow.exceptions import MlflowException
from mlflow.models import get_model_info
import mlflow.sklearn
from mlflow.tracking import MlflowClient
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from kmeans_mlops_pipeline import load_data
from mlflow_tracking import HERE, MODEL_NAME, configure_tracking




def verify_records(report):
    """Check persisted run status, parameters, metrics, and model registry."""
    client = MlflowClient()
    recorded = client.get_run(report["tracking"]["run_id"])
    assert recorded.info.status == "FINISHED", recorded.info.status
    expected = {"n_clusters": "25", "max_iter": "500", "n_init": "5",
                "random_state": "42", "algorithm": "lloyd", "pca_components": "75",
                "tfidf_token_pattern": r"(?u)\b\w+\b",
                "dataset_sha256": report["input_sha256"]}
    for name, value in expected.items():
        assert recorded.data.params[name] == value, name
    np.testing.assert_allclose(recorded.data.metrics["inertia"], report["final_inertia"],
                               rtol=1e-10, atol=1e-8)
    assert recorded.data.metrics["n_iter"] == report["final_iterations"]
    assert recorded.data.metrics["pca_explained_variance_ratio"] == (
        report["expanded_pca"]["explained_variance_ratio"])
    version = report["tracking"]["registered_model_uri"].rsplit("/", 1)[1]
    registered = client.get_model_version(MODEL_NAME, version)
    assert registered.status == "READY"
    assert registered.run_id == recorded.info.run_id
    return {"run_id": recorded.info.run_id, "status": recorded.info.status,
            "parameters": recorded.data.params, "metrics": recorded.data.metrics,
            "registered_model_uri": report["tracking"]["registered_model_uri"],
            "model_uri": report["tracking"]["model_uri"],
            "artifact_uri": recorded.info.artifact_uri,
            "registered_model_status": registered.status}


def verify_inference(report):
    """Reconstruct real-data inputs and compare every persisted cluster label."""
    client = MlflowClient()
    model_uri = report["tracking"]["registered_model_uri"]
    native = mlflow.sklearn.load_model(model_uri)
    assert native.n_clusters == 25 and native.max_iter == 500
    assert native.n_init == 5 and native.random_state == 42
    generic = mlflow.pyfunc.load_model(model_uri)
    info = get_model_info(model_uri)
    assert info.signature is not None
    assert info.saved_input_example_info is not None
    with tempfile.TemporaryDirectory(dir=HERE / ".runtime") as temporary:
        artifact = client.download_artifacts(report["tracking"]["run_id"],
                                             "reproduction/preprocessing.joblib", temporary)
        preprocessing = joblib.load(artifact)
    source = HERE.parent / "module_8/cleaned_gradcafe.json"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == report["input_sha256"]
    frame, _ = load_data(source)
    features = preprocessing.transform(frame["Program"])
    expected = pd.read_json(HERE / "outputs/clustered_data.json")["cluster"].to_numpy()
    np.testing.assert_array_equal(native.predict(features), expected)
    np.testing.assert_array_equal(generic.predict(features), expected)
    np.testing.assert_allclose(-native.score(features), report["final_inertia"], rtol=1e-10)
    rejected = False
    try:
        generic.predict(features[:2, :-1])
    except MlflowException:
        rejected = True
    else:
        raise AssertionError("Model signature accepted 74 rather than 75 components")
    return {"prediction_rows": len(expected), "native_predictions_match": True,
            "pyfunc_predictions_match": True, "fitted_preprocessing_reloaded": True,
            "input_example_saved": True, "signature": str(info.signature),
            "wrong_input_shape_rejected": rejected}


def verify_baseline_artifacts():
    """Confirm the complete elbow curve and baseline sample were preserved."""
    baseline = HERE.parent / "module_9"
    curve = pd.read_csv(HERE / "outputs/elbow_values.csv")
    assert curve["k"].tolist() == list(range(1, 101))
    assert np.isfinite(curve["inertia"]).all()
    report = json.loads((HERE / "outputs/results.json").read_text())
    np.testing.assert_allclose(curve.loc[curve["k"].eq(25), "inertia"].iloc[0],
                               report["final_inertia"])
    pd.testing.assert_frame_equal(pd.read_csv(baseline / "cluster_sample.csv"),
                                  pd.read_csv(HERE / "outputs/cluster_sample.csv"))
    return {"all_100_elbow_results_valid": True, "seeded_sample_matches": True}


def main():
    """Write reviewable evidence after training has closed its MLflow run."""
    configure_tracking()
    report = json.loads((HERE / "outputs/results.json").read_text())
    with threadpool_limits(limits=1):
        validation = {**verify_records(report), **verify_inference(report),
                      **verify_baseline_artifacts()}
    destination = HERE / "reports/tracking_validation.json"
    destination.write_text(json.dumps(validation, indent=2) + "\n")
    MlflowClient().log_artifact(report["tracking"]["run_id"], str(destination),
                               artifact_path="verification")
    print(json.dumps(validation, indent=2))


if __name__ == "__main__":
    main()
