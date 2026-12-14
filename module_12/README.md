# Module 12 — NumPy neural network

Implemented a 6–6–1 neural network in NumPy to predict graduate admissions outcomes. Scikit-learn is used for the 80/20 train/test split. The original run reached 71.31% test accuracy. The synthetic applicant examples are in [artificial_applicants.csv](artificial_applicants.csv).

Install the pinned dependencies with Python 3.14.4. For the gradient and stopping-rule checks:

```sh
python -m pip install -r requirements.txt
python neural_network.py --check
```

To train on a compatible admissions JSONL file that you supply:

```sh
python neural_network.py --data /path/to/applicants.jsonl --output reproduced
```

Training writes metrics, history, a plot, and a checkpoint to the output directory.
