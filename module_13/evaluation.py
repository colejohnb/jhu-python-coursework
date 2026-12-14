"""Calculate common classification metrics in Rejected, Accepted order."""

import numpy as np
from sklearn.metrics import (
    accuracy_score, confusion_matrix, precision_recall_fscore_support,
)


def classification(labels, acceptance_scores):
    """Measure Accepted as the positive class at an acceptance threshold of 0.5."""
    predictions = (np.asarray(acceptance_scores) >= 0.5).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(
        labels, predictions, average="binary", zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(labels, predictions)),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "confusion_matrix": confusion_matrix(labels, predictions, labels=[0, 1]).tolist(),
        "true_balance": np.bincount(labels, minlength=2).tolist(),
        "predicted_balance": np.bincount(predictions, minlength=2).tolist(),
    }
