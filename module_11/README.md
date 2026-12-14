# Module 11 — MLOps Pipeline

## Overview

This Johns Hopkins 605.256 project extends Module 9's GradCafe KMeans model
with MLflow experiment tracking and optional Weights & Biases (W&B) tracking.
Both backends use the same preprocessing and model-training workflow.
Extract `module_11/` alongside the existing `module_8/` directory. The input
dataset is `module_8/cleaned_gradcafe.json` and is not duplicated in this ZIP.

## Installation

Python 3.10 or later is required; the pinned dependencies were tested with
Python 3.14.4 in the repository's existing `.venv`. Run from the repository root:

```sh
# If needed, create the tested environment first: python3.14 -m venv .venv
.venv/bin/python -m pip install -r module_11/requirements.txt
# Optional W&B dependencies and authentication:
.venv/bin/python -m pip install -r module_11/requirements-wandb.txt
.venv/bin/python -m wandb login --verify
```

Enter credentials only through W&B's authentication prompt, never in source files.

## Running the Pipeline

Start the MLflow server in a separate terminal:

```sh
cd module_11
../.venv/bin/mlflow server --host 127.0.0.1 --port 8080 --workers 1 --backend-store-uri sqlite:///mlflow.db --artifacts-destination ./mlartifacts
```

From the repository root, run the default MLflow backend or select W&B:

```sh
.venv/bin/python module_11/kmeans_mlops_pipeline.py
WANDB_ENTITY=cole-john-b-johns-hopkins-university .venv/bin/python module_11/kmeans_mlops_pipeline.py --tracking-backend wandb
```

MLflow outputs go to `module_11/outputs/`; W&B outputs go to `module_11/outputs/wandb/`.
Use `--data` and `--output` to override the input and output paths.

## Model Configuration and Results

The corrected runs use 25 clusters and a 500-iteration limit:

| Setting or metric | Value |
|---|---:|
| PCA components | 75 |
| KMeans clusters | 25 |
| Inertia | 6880.218085470489 |
| Iterations | 8 |
| PCA explained variance | 82.4921% |
| Dataset size | 28,818 rows |

KMeans uses `max_iter=500`, `n_init=5`, `random_state=42`, and `algorithm="lloyd"`.

## Experiment Tracking

Both backends record parameters, metrics, the dataset hash, preprocessing metadata,
trained model artifacts, and analysis outputs. MLflow saves a registered KMeans
model and fitted preprocessing; W&B saves a versioned TF-IDF/PCA/KMeans pipeline.
View MLflow at [localhost:8080](http://localhost:8080), under
`Module 11 - GradCafe KMeans MLOps` (registered model version 3), or open the verified
[W&B project](https://forge.coreweave.com/wandb/cole-john-b-johns-hopkins-university/module11-gradcafe-kmeans).

## Screenshots

MLflow: [Run](cluster_run.png), [Run details](cluster_details.png), [Model](model_details.png).
W&B: [Run](wandb_run.png), [Run details](wandb_details.png), [Artifact](wandb_artifact.png).

## Files

- `kmeans_mlops_pipeline.py`: shared preprocessing, training, analysis, and CLI.
- All runtime tracking code is inside `kmeans_mlops_pipeline.py`, as required by the rubric.
- `requirements.txt`, `requirements-wandb.txt`: core and optional W&B dependencies.
- PNG screenshots document completed tracking runs and model artifacts.
