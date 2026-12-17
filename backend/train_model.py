
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay,
    average_precision_score,
    roc_auc_score,
    precision_recall_curve,
)

BASE = Path(__file__).resolve().parent
DATA = BASE / "data" / "creditcard.csv"
MODELS = BASE / "models"

MODELS.mkdir(exist_ok=True)

print("Loading fraud dataset...")
df = pd.read_csv(DATA)

features = [f"V{i}" for i in range(1, 29)] + ["Amount"]

df = df[features + ["Time", "Class"]]
df = df.dropna().sort_values("Time").reset_index(drop=True)

print("Total transactions:", len(df))
print("Fraudulent:", int(df["Class"].sum()))
print("Legitimate:", int((df["Class"] == 0).sum()))

# Chronological split: 70% training, 15% validation, 15% testing
train_end = int(len(df) * 0.70)
val_end = int(len(df) * 0.85)

train = df.iloc[:train_end]
val = df.iloc[train_end:val_end]
test = df.iloc[val_end:]

X_train = train[features]
y_train = train["Class"]

X_val = val[features]
y_val = val["Class"]

X_test = test[features]
y_test = test["Class"]

print("\nTraining fraud detection model...")

model = HistGradientBoostingClassifier(
    max_iter=100,
    learning_rate=0.1,
    max_depth=6,
    class_weight="balanced",
    random_state=42
)

model.fit(X_train, y_train)

# Select classification threshold using validation data only
val_scores = model.predict_proba(X_val)[:, 1]

precision, recall, thresholds = precision_recall_curve(
    y_val, val_scores
)

f1 = (
    2 * precision[:-1] * recall[:-1]
    / (precision[:-1] + recall[:-1] + 1e-10)
)

threshold = float(thresholds[np.argmax(f1)])

# Evaluate against untouched test data
scores = model.predict_proba(X_test)[:, 1]
predictions = (scores >= threshold).astype(int)

report = classification_report(
    y_test, predictions,
    output_dict=True,
    zero_division=0
)

matrix = confusion_matrix(y_test, predictions, labels=[0, 1])

metrics = {
    "dataset": "ULB Credit Card Fraud Detection",
    "algorithm": "Histogram Gradient Boosting",
    "total_transactions": len(df),
    "training_rows": len(train),
    "validation_rows": len(val),
    "test_rows": len(test),
    "threshold": threshold,
    "accuracy": report["accuracy"],
    "precision": report["1"]["precision"],
    "recall": report["1"]["recall"],
    "f1_score": report["1"]["f1-score"],
    "average_precision": float(
        average_precision_score(y_test, scores)
    ),
    "roc_auc": float(roc_auc_score(y_test, scores)),
    "confusion_matrix": matrix.tolist()
}

joblib.dump(
    {
        "model": model,
        "features": features,
        "threshold": threshold
    },
    MODELS / "creditcard_fraud_model.joblib"
)

with open(MODELS / "metrics.json", "w") as file:
    json.dump(metrics, file, indent=4)

ConfusionMatrixDisplay(
    confusion_matrix=matrix,
    display_labels=["Legitimate", "Fraud"]
).plot(cmap="Blues")

plt.title("FraudShield AI - Model Evaluation")
plt.tight_layout()
plt.savefig(MODELS / "confusion_matrix.png", dpi=200)
plt.close()

print("\nMODEL TRAINING COMPLETED")
print(json.dumps(metrics, indent=4))
print("\nModel saved in:", MODELS)
