"""Reload the trained model and score one applicant locally."""

import argparse
import json
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from preprocessing import FIELDS, HERE, LABELS, MAX_LENGTH, applicant_text, normalize, tokenize

DEFAULT_MODEL = HERE / "training_run" / "saved_model"


class Predictor:
    """Keep the loaded model and tokenizer available across requests."""

    def __init__(self, directory=DEFAULT_MODEL):
        metadata = json.loads((directory / "preprocessing.json").read_text())
        if metadata != {"labels": LABELS, "max_length": MAX_LENGTH, "fields": list(FIELDS)}:
            raise ValueError("Saved preprocessing metadata does not match this app.")
        self.tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            directory, local_files_only=True, use_safetensors=True
        ).eval()
        if self.model.config.label2id != LABELS:
            raise ValueError("Saved model labels do not match this app.")

    def predict(self, features):
        """Score validated fields with the same serializer and tokenizer as training."""
        encoded = tokenize(self.tokenizer, applicant_text(features), return_tensors="pt")
        with torch.inference_mode():
            acceptance = self.model(**encoded).logits.softmax(dim=1)[0, 1].item()
        accepted = acceptance >= 0.5
        return {"prediction": "Accepted" if accepted else "Rejected",
                "model_score": acceptance if accepted else 1 - acceptance,
                "acceptance_score": acceptance}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON object or list of applicant objects")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    args = parser.parse_args()
    records = json.loads(args.input.read_text())
    if isinstance(records, dict):
        records = [records]
    predictor = Predictor(args.model)
    for record in records:
        if not isinstance(record, dict) or any(isinstance(value, (list, dict)) for value in record.values()):
            parser.error("Use applicant objects with scalar field values.")
        features, errors = normalize(record, strict=True)
        if errors:
            parser.error(json.dumps(errors))
        print(json.dumps(predictor.predict(features)))


if __name__ == "__main__":
    main()
