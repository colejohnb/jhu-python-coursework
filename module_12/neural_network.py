"""Module 12: a NumPy 6-6-1 admissions classifier and reproducible evaluation.

Only train_test_split uses scikit-learn. Medians and scaling are fitted on
training rows; the assignment explicitly uses test MSE for early stopping.
"""

import argparse
from contextlib import redirect_stdout
from importlib import metadata
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

plt.switch_backend("Agg")

RANDOM_SEED = 42
HIDDEN_UNITS = 6
LEARNING_RATE = 0.05
MAX_EPOCHS = 10000
PATIENCE = 100
FEATURES = ["gpa", "gre", "gre_v", "gre_aw", "ms_vs_phd", "international_vs_local"]
PARAMETERS = ("W1", "b1", "W2", "b2")
HERE = Path(__file__).resolve().parent


def sigmoid(values):
    """Keep exponentials finite; this matches the supplied sigmoid template."""
    return 1.0 / (1.0 + np.exp(-np.clip(values, -50, 50)))


def mse(actual, predicted):
    """Mean squared error for one sigmoid output per observation."""
    return float(np.mean((actual - predicted) ** 2))


class TrainingPreprocessor:
    """Fit median imputation and population-standard-deviation scaling once."""

    def __init__(self):
        self.medians = None
        self.means = None
        self.raw_stds = None
        self.stds = None

    def fit(self, training):
        """Learn statistics from training rows only, after the split."""
        self.medians = np.nanmedian(training, axis=0)
        if not np.isfinite(self.medians).all():
            raise ValueError("A feature is entirely missing in the training set")
        # Impute before calculating the training means and standard deviations.
        filled = np.where(np.isnan(training), self.medians, training)
        self.means = filled.mean(axis=0)
        self.raw_stds = filled.std(axis=0, ddof=0)
        self.stds = np.where(self.raw_stds == 0, 1.0, self.raw_stds)
        return self

    def transform(self, values):
        """Apply stored training statistics to train, test, or artificial rows."""
        filled = np.where(np.isnan(values), self.medians, values)
        return (filled - self.means) / self.stds


class TwoLayerNet:
    """Fully connected 6-6-1 network, sigmoid at hidden and output layers.

    W1=(6,6), b1=(1,6), W2=(6,1), b2=(1,1). The hidden layer learns six
    nonlinear combinations of standardized inputs. The output sigmoid maps
    their weighted combination to (0,1), a probability-like acceptance score;
    it is not a validated or calibrated real-world admissions probability.
    """

    def __init__(self, input_dim=6, hidden_dim=HIDDEN_UNITS, seed=RANDOM_SEED):
        rng = np.random.default_rng(seed)
        self.W1 = rng.normal(0.0, 0.1, size=(input_dim, hidden_dim))
        self.b1 = np.zeros((1, hidden_dim))
        self.W2 = rng.normal(0.0, 0.1, size=(hidden_dim, 1))
        self.b2 = np.zeros((1, 1))
        self.a1 = None
        self.y_hat = None

    def forward(self, inputs):
        """Cache sigmoid hidden activations and one score per input row."""
        # Each row becomes six hidden activations, then one acceptance score.
        self.a1 = sigmoid(inputs @ self.W1 + self.b1)
        self.y_hat = sigmoid(self.a1 @ self.W2 + self.b2)
        return self.y_hat

    def backward(self, inputs, target, learning_rate=LEARNING_RATE):
        """Compute all derivatives using pre-update weights, then take one step."""
        # d(mean((prediction-y)^2))/d(z2), including output sigmoid derivative.
        dz2 = (2.0 / len(inputs)) * (self.y_hat - target) * self.y_hat * (1 - self.y_hat)
        dw2 = self.a1.T @ dz2
        db2 = dz2.sum(axis=0, keepdims=True)
        # Propagate the output gradient through the original W2 and hidden sigmoid.
        dz1 = (dz2 @ self.W2.T) * self.a1 * (1 - self.a1)
        dw1 = inputs.T @ dz1
        db1 = dz1.sum(axis=0, keepdims=True)
        gradients = {"W1": dw1, "b1": db1, "W2": dw2, "b2": db2}
        # Update only after computing both layers' gradients from the same weights.
        for name, gradient in gradients.items():
            setattr(self, name, getattr(self, name) - learning_rate * gradient)
        return gradients

    def predict_proba(self, inputs):
        """Return acceptance-like scores using the currently stored weights."""
        return self.forward(inputs)

    def predict(self, inputs, threshold=0.5):
        """Label a score at least 0.5 as Accepted, otherwise Rejected."""
        return (self.predict_proba(inputs) >= threshold).astype(int)

    def snapshot(self):
        """Deep-copy arrays so later updates cannot change the best checkpoint."""
        return {name: getattr(self, name).copy() for name in PARAMETERS}

    def restore(self, parameters):
        """Restore independent copies of every weight and bias array."""
        for name in PARAMETERS:
            setattr(self, name, parameters[name].copy())


def export_module8(source, destination):
    """Adapt the existing Module 8 array to the assignment's JSON Lines schema."""
    records = json.loads(source.read_text())
    field_map = {
        "gpa": "GPA",
        "gre": "GRE",
        "gre_v": "GRE V",
        "gre_aw": "GRE AW",
        "masters_or_phd": "Degree",
        "citizenship": "US/International",
        "applicant_status": "outcome",
    }
    missing = set(field_map.values()) - set(records[0])
    if missing:
        raise ValueError(f"Module 8 source lacks fields: {sorted(missing)}")
    with destination.open("w", encoding="utf-8") as stream:
        for number, record in enumerate(records):
            row = {target: record.get(original) for target, original in field_map.items()}
            row["source_row"] = number
            if row["masters_or_phd"] == "Master's":
                row["masters_or_phd"] = "Masters"
            stream.write(json.dumps(row, allow_nan=False) + "\n")
    manifest = {
        "source_path": "module_8/cleaned_gradcafe.json",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "jsonl_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
        "original_rows": len(records),
        "field_mapping": field_map,
        "degree_alias": {"Master's": "Masters"},
        "outcomes": {
            str(k): int(v)
            for k, v in pd.Series([r["outcome"] for r in records]).value_counts().items()
        },
    }
    destination.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def load_data(path):
    """Apply only the specified outcome/degree filters and explicit encodings."""
    original = pd.read_json(path, lines=True)
    required = {
        "gpa",
        "gre",
        "gre_v",
        "gre_aw",
        "masters_or_phd",
        "citizenship",
        "applicant_status",
    }
    if not required.issubset(original.columns):
        raise ValueError(f"Missing fields: {sorted(required - set(original.columns))}")
    keep = original["applicant_status"].isin(["Accepted", "Rejected"]) & original[
        "masters_or_phd"
    ].isin(["Masters", "PhD"])
    cleaned = original.loc[keep].copy()
    for column in FEATURES[:4]:
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce").astype(float)
        cleaned[column] = cleaned[column].where(np.isfinite(cleaned[column]), np.nan)
    cleaned["ms_vs_phd"] = cleaned["masters_or_phd"].map({"PhD": 1.0, "Masters": 0.0})
    # Unknown/Other citizenship is missing, not an invented local label; the
    # required training-median imputer later handles this missing binary value.
    cleaned["international_vs_local"] = cleaned["citizenship"].map(
        {"International": 1.0, "Local": 0.0, "American": 0.0}
    )
    cleaned["target"] = cleaned["applicant_status"].map({"Accepted": 1, "Rejected": 0})
    audit = {
        "original_rows": len(original),
        "filtered_rows": len(cleaned),
        "accepted": int(cleaned["target"].sum()),
        "rejected": int((cleaned["target"] == 0).sum()),
        "features": FEATURES,
        "missing_by_feature": cleaned[FEATURES].isna().sum().to_dict(),
        "citizenship_counts": cleaned["citizenship"].fillna("Missing").value_counts().to_dict(),
    }
    print("DATA PREPARATION\n" + json.dumps(audit, indent=2))
    print("First cleaned rows:\n" + cleaned[FEATURES + ["target"]].head().to_string(index=False))
    return cleaned, audit


def train(
    model,
    x_train,
    y_train,
    x_test,
    y_test,
    max_epochs=MAX_EPOCHS,
    patience=PATIENCE,
    print_progress=True,
):
    """Full-batch gradient descent and strict test-MSE patience stopping."""
    best_loss = float("inf")
    best_epoch = 0
    best_parameters = None
    stale_epochs = 0
    history = []
    for epoch in range(1, max_epochs + 1):
        # Required ordering: training loss is before the update; test loss is
        # after that update. Final train/test metrics share the restored weights.
        prediction = model.forward(x_train)
        train_loss = mse(y_train, prediction)
        model.backward(x_train, y_train, LEARNING_RATE)
        test_prediction = model.forward(x_test)
        test_loss = mse(y_test, test_prediction)
        test_accuracy = float(np.mean((test_prediction >= 0.5) == y_test))
        history.append(
            {
                "epoch": epoch,
                "train_mse": train_loss,
                "test_mse": test_loss,
                "test_accuracy": test_accuracy,
            }
        )
        # Reset patience only when the monitored MSE reaches a new minimum.
        if test_loss < best_loss:
            best_loss = test_loss
            best_epoch = epoch
            best_parameters = model.snapshot()
            stale_epochs = 0
        else:
            stale_epochs += 1
        if print_progress and (epoch % 100 == 0):
            print(
                f"Epoch {epoch:5d} | train MSE {train_loss:.10f} | "
                f"test MSE {test_loss:.10f} | test accuracy {test_accuracy:.4%}",
                flush=True,
            )
        if stale_epochs >= patience:
            break
    stopped_parameters = model.snapshot()
    # Final metrics and applicant predictions must use the best epoch.
    model.restore(best_parameters)
    assert all(np.array_equal(getattr(model, k), best_parameters[k]) for k in PARAMETERS)
    restored_loss = mse(y_test, model.predict_proba(x_test))
    if not np.isclose(restored_loss, best_loss, rtol=0, atol=1e-14):
        raise AssertionError("Restored checkpoint does not reproduce best test MSE")
    final = {
        "best_epoch": best_epoch,
        "best_test_mse": best_loss,
        "epochs_run": len(history),
        "stop_reason": "patience" if stale_epochs >= patience else "max_epochs",
        "epochs_without_improvement": stale_epochs,
        "best_weights_restored": True,
        "stopped_weights_differ_from_best": any(
            not np.array_equal(stopped_parameters[k], best_parameters[k]) for k in PARAMETERS
        ),
        "restored_test_mse": restored_loss,
    }
    return pd.DataFrame(history), final


def artificial_applicants(model, preprocessor):
    """Use the prompt's contrasting applicants and the stored training transform."""
    frame = pd.DataFrame(
        [[3.9, 330.0, 165.0, 4.5, 1.0, 1.0], [3.2, 300.0, 150.0, 3.0, 0.0, 0.0]], columns=FEATURES
    )
    array = frame.to_numpy(dtype=float)
    scaled = preprocessor.transform(array)
    frame["predicted_probability"] = model.predict_proba(scaled).ravel()
    frame["predicted_label"] = model.predict(scaled).ravel()
    frame["predicted_status"] = frame["predicted_label"].map({1: "Accepted", 0: "Rejected"})
    return frame


def save_curve(history, best_epoch, output):
    """Save the required labeled train/test MSE figure."""
    figure, axis = plt.subplots(figsize=(9, 5))
    axis.plot(history["epoch"], history["train_mse"], label="Training MSE (before update)")
    axis.plot(history["epoch"], history["test_mse"], label="Test MSE (after update)")
    axis.axvline(best_epoch, color="#666666", linestyle="--", label=f"Best epoch: {best_epoch}")
    axis.set(
        title="6-6-1 NumPy network: training and test MSE",
        xlabel="Epoch",
        ylabel="Mean squared error",
    )
    axis.legend()
    axis.grid(alpha=0.2)
    figure.tight_layout()
    figure.savefig(output / "mse_curve.png", dpi=180)
    plt.close(figure)


def run(data, output):
    """Train once on the real data and save transparent reproduction evidence."""
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=True)
    cleaned, audit = load_data(data)
    # No stratification: match the exact split arguments given in the PDF.
    train_index, test_index = train_test_split(
        np.arange(len(cleaned)), test_size=0.2, random_state=42, shuffle=True
    )
    raw = cleaned[FEATURES].to_numpy(dtype=float)
    labels = cleaned[["target"]].to_numpy(dtype=float)
    preprocessing = TrainingPreprocessor().fit(raw[train_index])
    x_train = preprocessing.transform(raw[train_index])
    x_test = preprocessing.transform(raw[test_index])
    print("\nTRAIN-ONLY PREPROCESSING")
    print(f"Training rows: {len(train_index)}; test rows: {len(test_index)}")
    print(
        pd.DataFrame(
            {
                "median": preprocessing.medians,
                "mean": preprocessing.means,
                "raw_std": preprocessing.raw_stds,
                "scaling_std": preprocessing.stds,
            },
            index=FEATURES,
        ).to_string()
    )
    print("Fit medians/means/stds on training rows only to prevent test-data leakage.")
    print("Means/stds use imputed training values; std uses ddof=0.\n")
    print("FULL TRAINING PRINTOUTS (every 100 epochs)")
    model = TwoLayerNet()
    history, final = train(model, x_train, labels[train_index], x_test, labels[test_index])
    final.update(audit)
    final.update(
        {
            "train_rows": len(train_index),
            "test_rows": len(test_index),
            "final_train_accuracy": float(np.mean(model.predict(x_train) == labels[train_index])),
            "final_test_accuracy": float(np.mean(model.predict(x_test) == labels[test_index])),
            "final_train_mse": mse(labels[train_index], model.predict_proba(x_train)),
            "test_majority_baseline": float(
                max(labels[test_index].mean(), 1 - labels[test_index].mean())
            ),
            "test_confusion_matrix": [
                [
                    int(
                        np.sum(
                            (labels[test_index] == actual) & (model.predict(x_test) == predicted)
                        )
                    )
                    for predicted in [0, 1]
                ]
                for actual in [0, 1]
            ],
            "test_predicted_acceptances": int(model.predict(x_test).sum()),
            "elapsed_seconds": time.perf_counter() - started,
            "data_sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
            "python": platform.python_version(),
            "versions": {
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "matplotlib": matplotlib.__version__,
                "scikit-learn": metadata.version("scikit-learn"),
            },
            "configuration": {
                "random_seed": RANDOM_SEED,
                "hidden_units": HIDDEN_UNITS,
                "learning_rate": LEARNING_RATE,
                "max_epochs": MAX_EPOCHS,
                "patience": PATIENCE,
                "test_size": 0.2,
                "shuffle": True,
            },
            "preprocessing": {
                "medians": preprocessing.medians.tolist(),
                "means": preprocessing.means.tolist(),
                "stds": preprocessing.stds.tolist(),
                "ddof": 0,
                "statistics_source": "training partition only",
            },
        }
    )
    applicants = artificial_applicants(model, preprocessing)
    history.to_csv(output / "training_history.csv", index=False)
    applicants.to_csv(output / "artificial_applicants.csv", index=False)
    np.savez(
        output / "best_model.npz",
        **model.snapshot(),
        medians=preprocessing.medians,
        means=preprocessing.means,
        stds=preprocessing.stds,
        train_index=train_index,
        test_index=test_index,
    )
    save_curve(history, final["best_epoch"], output)
    (output / "results.json").write_text(json.dumps(final, indent=2, allow_nan=False) + "\n")
    print("\nFINAL EVALUATION (best checkpoint restored)\n" + json.dumps(final, indent=2))
    print("\nARTIFICIAL APPLICANTS\n" + applicants.to_string(index=False))
    if final["final_test_accuracy"] < 0.53:
        print("REQUIREMENT NOT MET: test accuracy is below 53%; no hyperparameters were altered.")
    return final


def check_implementation():
    """Numerically check backprop, train-only scaling, and checkpoint restoration."""
    rng = np.random.default_rng(7)
    inputs = rng.normal(size=(5, 6))
    targets = np.array([[0.0], [1.0], [0.0], [1.0], [1.0]])
    model = TwoLayerNet()
    model.forward(inputs)
    original = model.snapshot()
    analytic = model.backward(inputs, targets, learning_rate=0.0)
    maximum_error = 0.0
    for name in PARAMETERS:
        for index in np.ndindex(original[name].shape):
            weights = getattr(model, name)
            base = weights[index]
            weights[index] = base + 1e-5
            plus = mse(targets, model.forward(inputs))
            weights[index] = base - 1e-5
            minus = mse(targets, model.forward(inputs))
            weights[index] = base
            numerical = (plus - minus) / 2e-5
            maximum_error = max(maximum_error, abs(numerical - analytic[name][index]))
    assert maximum_error < 1e-8, maximum_error
    model.restore(original)
    model.forward(inputs)
    model.backward(inputs, targets, LEARNING_RATE)
    for name in PARAMETERS:
        np.testing.assert_allclose(
            getattr(model, name), original[name] - LEARNING_RATE * analytic[name]
        )
    preprocessor = TrainingPreprocessor().fit(np.array([[1.0, 2.0], [3.0, 2.0], [np.nan, 2.0]]))
    np.testing.assert_array_equal(preprocessor.medians, [2.0, 2.0])
    np.testing.assert_array_equal(preprocessor.stds[1], 1.0)
    saved = preprocessor.means.copy()
    assert np.isfinite(preprocessor.transform(np.array([[np.nan, 1000000.0]]))).all()
    np.testing.assert_array_equal(preprocessor.means, saved)

    # A deterministic stand-in isolates the stopping/checkpoint state machine.
    class CheckpointProbe:
        """Make the best test epoch precede 100 strictly worse epochs."""

        def __init__(self):
            """Start before the first simulated update."""
            self.step = 0

        def forward(self, values):
            """Return a lower-loss score only at the first update."""
            return np.full((len(values), 1), 0.2 if self.step == 1 else 0.4)

        def backward(self, *_args):
            """Advance one simulated update."""
            self.step += 1

        def snapshot(self):
            """Store the simulated epoch in independent arrays."""
            return {name: np.array([self.step]) for name in PARAMETERS}

        def restore(self, weights):
            """Restore the checkpoint and the public parameter arrays."""
            self.step = int(weights["W1"][0])
            for name, value in weights.items():
                setattr(self, name, value.copy())

        def predict_proba(self, values):
            """Evaluate the currently restored checkpoint."""
            return self.forward(values)

    probe = CheckpointProbe()
    history, final = train(
        probe,
        inputs,
        np.zeros((5, 1)),
        inputs,
        np.zeros((5, 1)),
        max_epochs=200,
        patience=100,
        print_progress=False,
    )
    assert final["best_epoch"] == 1 and len(history) == 101
    assert final["stop_reason"] == "patience" and probe.step == 1
    checks = {
        "finite_difference_parameters": 49,
        "maximum_absolute_gradient_error": maximum_error,
        "gradient_descent_update": "PASS",
        "train_only_preprocessing": "PASS",
        "zero_std_replacement": "PASS",
        "patience_100_and_best_restore": "PASS",
    }
    print(json.dumps(checks, indent=2))
    return checks


class Tee:
    """Mirror all required printouts to the terminal and complete training log."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, value):
        """Write each message to every destination."""
        for stream in self.streams:
            stream.write(value)

    def flush(self):
        """Flush each destination for live progress reporting."""
        for stream in self.streams:
            stream.flush()


def main():
    """Load the JSONL snapshot, optionally regenerate it, or run verification."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=HERE / "applicant_data.jsonl")
    parser.add_argument(
        "--source", type=Path, help="Regenerate JSONL from the Module 8 cleaned JSON"
    )
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument(
        "--check", action="store_true", help="Run numerical and stopping-rule checks"
    )
    args = parser.parse_args()
    if args.check:
        check_implementation()
        return
    args.output.mkdir(parents=True, exist_ok=True)
    if args.source:
        export_module8(args.source, args.data)
    with (args.output / "training.log").open("w") as log:
        with redirect_stdout(Tee(sys.stdout, log)):
            run(args.data, args.output)


if __name__ == "__main__":
    main()
