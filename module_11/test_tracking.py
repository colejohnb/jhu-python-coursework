"""Functional checks for CLI dispatch, backend isolation, and failure handling."""

import contextlib
import io
import sys

import unittest
from unittest.mock import patch, sentinel

import numpy as np

import kmeans_mlops_pipeline as pipeline


class TrackingTests(unittest.TestCase):
    """Protect the shared training entry point and default MLflow behavior."""

    def check_cli(self, arguments, backend, output):
        """Execute argument parsing and check which shared trainer is called."""
        with patch.object(sys, "argv", ["pipeline", *arguments]), patch.object(
            pipeline, "tracking_session"
        ) as session, patch.object(pipeline, "run") as train:
            session.return_value.__enter__.return_value = sentinel.tracker
            pipeline.main()
            session.assert_called_once_with(backend)
            train.assert_called_once_with(
                (pipeline.HERE.parent / "module_8/cleaned_gradcafe.json").resolve(),
                output.resolve(),
                sentinel.tracker,
            )

    def test_required_estimator_settings(self):
        """Fit the actual helper to confirm settings reach the estimator."""
        fitted = pipeline.fit_kmeans(np.arange(120).reshape(40, 3), 25)
        self.assertEqual(fitted.n_clusters, 25)
        self.assertEqual(fitted.max_iter, 500)
        self.assertEqual(fitted.n_init, 5)
        self.assertEqual(fitted.random_state, 42)

    def test_default_preserves_mlflow_output(self):
        """An invocation without flags preserves the Phase 2 default."""
        self.check_cli([], "mlflow", pipeline.HERE / "outputs")

    def test_wandb_keeps_mlflow_results(self):
        """W&B uses the same trainer and a separate default output directory."""
        self.check_cli(["--tracking-backend", "wandb"], "wandb", pipeline.HERE / "outputs/wandb")

    def test_explicit_output_is_respected(self):
        """The alternative backend retains the original output override."""
        output = pipeline.HERE / ".runtime/test-output"
        self.check_cli(["--tracking-backend", "wandb", "--output", str(output)], "wandb", output)

    def test_invalid_backend_rejected_before_training(self):
        """Invalid CLI input does not start a run or train a model."""
        with patch.object(sys, "argv", ["pipeline", "--tracking-backend", "invalid"]), patch.object(
            pipeline, "run"
        ) as train, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                pipeline.main()
            train.assert_not_called()

    def test_wandb_does_not_start_mlflow(self):
        """Only the chosen SDK owns a run; failures reach that SDK's context."""
        with patch.object(pipeline, "start_wandb_run") as imported, patch.object(
            pipeline.mlflow, "start_run"
        ) as mlflow_start:
            with self.assertRaisesRegex(RuntimeError, "training failed"):
                with pipeline.tracking_session("wandb"):
                    raise RuntimeError("training failed")
            mlflow_start.assert_not_called()
            imported.return_value.__exit__.assert_called_once()

    def test_mlflow_does_not_import_wandb(self):
        """The default backend remains usable without installing optional W&B."""
        with patch.object(pipeline, "start_wandb_run") as imported, patch.object(
            pipeline, "configure_mlflow_tracking"
        ) as configure, patch.object(pipeline.mlflow, "start_run") as started:
            with pipeline.tracking_session("mlflow") as tracker:
                self.assertIs(tracker.log_training, pipeline.log_mlflow_training)
            imported.assert_not_called()
            configure.assert_called_once()
            started.assert_called_once_with(run_name="rubric-kmeans-k25-max500-pca75")


if __name__ == "__main__":
    unittest.main()
