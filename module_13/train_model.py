"""Fine-tune DistilBERT, select on validation loss, and score the holdout once."""

import argparse
import hashlib
import json
import random
import time
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, DataCollatorWithPadding

from evaluation import classification
from preprocessing import (
    FIELDS, HERE, LABELS, MAX_LENGTH, SOURCE, applicant_text, load_cohort, partition, tokenize,
)

MODEL = "distilbert/distilbert-base-uncased"
MODEL_REVISION = "12040accade4e8a0f71eabdb258fecc2e7e948be"
SEED = 42
BATCH = 8
EPOCHS = 2
LR = 2e-5


class Applicants(Dataset):
    """Tokenize once, then let the data collator pad only to each batch's longest row."""

    def __init__(self, frame, tokenizer):
        self.texts = [applicant_text(record) for record in frame.to_dict("records")]
        self.tokens = tokenize(tokenizer, self.texts)
        self.labels = frame["label"].to_list()

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        item = {key: value[index] for key, value in self.tokens.items()}
        item["labels"] = self.labels[index]
        return item


def pass_batches(model, loader, device, optimizer=None):
    """Return sample-weighted cross-entropy and, during evaluation, softmax scores."""
    training = optimizer is not None
    model.train(training)
    total_loss, total_rows = 0.0, 0
    scores = []
    with torch.enable_grad() if training else torch.inference_mode():
        for step, batch in enumerate(loader, 1):
            batch = {name: value.to(device) for name, value in batch.items()}
            # PyTorch accumulates gradients, so clear them before each update.
            if training:
                optimizer.zero_grad(set_to_none=True)
            output = model(**batch)
            loss = output.loss
            if training:
                loss.backward()
                optimizer.step()
            else:
                scores.extend(output.logits.softmax(dim=1)[:, 1].cpu().tolist())
            # Weight the final short batch by its actual number of applicants.
            count = batch["labels"].numel()
            total_loss += loss.detach().item() * count
            total_rows += count
            if training and (step == 1 or step % 200 == 0):
                print(f"Step {step:4d}/{len(loader)} | mean loss {total_loss / total_rows:.5f}",
                      flush=True)
    return total_loss / total_rows, scores


def run(source, pretrained, revision, output, device):
    """Train exactly two epochs and retain the checkpoint with lowest validation loss."""
    started = time.perf_counter()
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    if device == "mps" and not torch.backends.mps.is_available():
        raise RuntimeError("MPS is unavailable. Run on the macOS host with GPU access.")
    original_count, cohort = load_cohort(source)
    fit, validation, test = partition(cohort)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    split = {"source_sha256": digest, "fit": fit.index.to_list(),
             "validation": validation.index.to_list(), "test": test.index.to_list()}
    (output / "split.json").write_text(json.dumps(split) + "\n")
    print(f"Original: {original_count:,} | eligible: {len(cohort):,}")
    print(cohort["label"].map({v: k for k, v in LABELS.items()}).value_counts().to_string())
    print("Features:", ", ".join(FIELDS))
    print(fit[list(FIELDS)].head(3).to_string(index=False))
    train_counts = np.bincount(fit["label"], minlength=2) + np.bincount(
        validation["label"], minlength=2
    )
    print(f"Outer train: {len(fit) + len(validation):,} rows | labels (0, 1): {train_counts.tolist()}")
    for name, subset in (("Fit", fit), ("Validation", validation), ("Held-out test", test)):
        print(f"{name}: {len(subset):,} rows | labels (0, 1): "
              f"{np.bincount(subset['label'], minlength=2).tolist()}")
    configuration = {
        "model": MODEL, "revision": revision, "tokenizer": MODEL, "max_length": MAX_LENGTH,
        "batch_size": BATCH, "epochs": EPOCHS, "learning_rate": LR, "optimizer": "AdamW",
        "device": device, "seed": SEED, "torch": str(torch.__version__),
    }
    print(json.dumps(configuration, indent=2), flush=True)
    location = {} if Path(pretrained).is_dir() else {"revision": revision}
    tokenizer = AutoTokenizer.from_pretrained(pretrained, **location)
    model = AutoModelForSequenceClassification.from_pretrained(
        pretrained, num_labels=2, label2id=LABELS,
        id2label={value: key for key, value in LABELS.items()}, use_safetensors=True, **location
    ).to(device)
    fit_data = Applicants(fit, tokenizer)
    for text in fit_data.texts[:3]:
        print("\nTraining example\n" + text)
    collator = DataCollatorWithPadding(tokenizer)
    fit_loader = DataLoader(fit_data, batch_size=BATCH, shuffle=True, collate_fn=collator,
                            generator=torch.Generator().manual_seed(SEED))
    val_loader = DataLoader(Applicants(validation, tokenizer), batch_size=BATCH,
                            collate_fn=collator)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR)
    best_loss = float("inf")
    history = []
    destination = output / "saved_model"
    for epoch in range(1, EPOCHS + 1):
        print(f"\nEpoch {epoch}/{EPOCHS}", flush=True)
        train_loss, _ = pass_batches(model, fit_loader, device, optimizer)
        val_loss, _ = pass_batches(model, val_loader, device)
        history.append({"epoch": epoch, "training_loss": train_loss, "validation_loss": val_loss})
        print(f"Epoch {epoch} | train {train_loss:.5f} | validation {val_loss:.5f}", flush=True)
        # Select by validation loss before loading any held-out test batches.
        if val_loss < best_loss:
            best_loss, best_epoch = val_loss, epoch
            model.save_pretrained(destination, safe_serialization=True)
            tokenizer.save_pretrained(destination)
            metadata = {"labels": LABELS, "max_length": MAX_LENGTH, "fields": list(FIELDS)}
            (destination / "preprocessing.json").write_text(json.dumps(metadata, indent=2) + "\n")
            print("Saved validation-selected model.", flush=True)
    del optimizer, model
    model = AutoModelForSequenceClassification.from_pretrained(destination, local_files_only=True).to(device)
    test_data = Applicants(test, tokenizer)
    test_loader = DataLoader(test_data, batch_size=BATCH, collate_fn=collator)
    test_loss, scores = pass_batches(model, test_loader, device)
    metrics = classification(test_data.labels, scores)
    examples = {"correct": [], "incorrect": []}
    for row_id, label, score, text in zip(test.index, test_data.labels, scores, test_data.texts):
        name = "correct" if (score >= 0.5) == label else "incorrect"
        if len(examples[name]) < 3:
            examples[name].append({"row": int(row_id), "label": label,
                                   "acceptance_score": score, "input": text})
    result = {"configuration": configuration, "history": history, "best_epoch": best_epoch,
              "test_loss": test_loss, **metrics, "examples": examples,
              "elapsed_seconds": time.perf_counter() - started}
    (output / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("\nHeld-out evaluation")
    print(json.dumps(result, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=SOURCE)
    parser.add_argument("--pretrained", default=MODEL)
    parser.add_argument("--revision", default=MODEL_REVISION, help="Pinned Hub revision or revision of a local snapshot")
    parser.add_argument("--output", type=Path, default=HERE / "training_run")
    parser.add_argument("--device", choices=("cpu", "mps"), default="mps")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "training.log").open("w", buffering=1) as log, redirect_stdout(log):
        run(args.data, args.pretrained, args.revision, args.output, args.device)


if __name__ == "__main__":
    main()
