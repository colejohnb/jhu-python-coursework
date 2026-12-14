"""Compatibility exports; submission implementation is in the single pipeline file."""

from kmeans_mlops_pipeline import (
    PROJECT,
    ARTIFACT_NAME,
    start_wandb_run as start_run,
    log_wandb_training as log_training,
    log_wandb_outputs as log_outputs,
)

__all__ = ["PROJECT", "ARTIFACT_NAME", "start_run", "log_training", "log_outputs"]
