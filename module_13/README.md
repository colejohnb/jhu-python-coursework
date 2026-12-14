# Module 13 — DistilBERT and Flask inference

Fine-tuned DistilBERT to predict graduate admissions outcomes and served predictions in Flask using the same preprocessing as training. The comparison used the same 4,879 held-out records as the NumPy baseline. DistilBERT achieved 65.75% F1 versus 58.41% for NumPy.

This source release expects a compatible admissions JSON dataset and a locally trained model. With Python 3.14.4:

```sh
python -m pip install -r requirements.txt
python train_model.py --data /path/to/cleaned_gradcafe.json --device cpu
python run.py
```

The default training output is `training_run/saved_model`. Open http://127.0.0.1:5000/will-you-get-in to try the saved model. The code pins the base model revision. See [BASE_MODEL_LICENSE](BASE_MODEL_LICENSE) for its license.
