import json
from pathlib import Path
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

# Clearly labeled synthetic/curated indicator dataset for reproducible Part 1 baseline evaluation
DATASET = [
    # Malicious / high-risk patterns (label = 1)
    ("http://sbi-kyc-urgent-verify.test/login", 1),
    ("https://hdfc-account-blocked-update.test/kyc", 1),
    ("http://upi-refund-claim-now.test/verify", 1),
    ("https://icici-pan-update-alert.test/signin", 1),
    ("http://free-gift-paytm-reward.test/claim", 1),
    ("https://verify-bank-otp-secure.test/auth", 1),
    ("http://kyc-suspension-notice.test/update", 1),
    ("https://axis-card-limit-upgrade.test/login", 1),
    ("http://electricity-bill-disconnect-urgent.test/pay", 1),
    ("https://income-tax-refund-claim-now.test/portal", 1),
    ("http://amazon-lucky-draw-prize.test/win", 1),
    ("https://fedex-customs-parcel-hold.test/pay-fee", 1),
    ("http://rbi-account-freeze-verify.test/kyc", 1),
    ("https://whatsapp-job-parttime-earning.test/join", 1),
    ("http://crypto-double-return-bonus.test/deposit", 1),
    ("https://fastag-kyc-expire-today.test/renew", 1),
    ("http://aadhaar-update-urgent-portal.test/verify", 1),
    ("https://epfo-withdrawal-instant-claim.test/login", 1),
    ("http://netflix-payment-failed-renew.test/card", 1),
    ("https://airtel-5g-sim-upgrade-kyc.test/otp", 1),
    # Benign / legitimate patterns (label = 0)
    ("https://www.google.com/", 0),
    ("https://sbi.co.in/web/customer-care", 0),
    ("https://www.hdfcbank.com/personal/need-help", 0),
    ("https://www.icicibank.com/customer-care", 0),
    ("https://cybercrime.gov.in/", 0),
    ("https://www.rbi.org.in/", 0),
    ("https://www.npci.org.in/", 0),
    ("https://github.com/fastapi/fastapi", 0),
    ("https://docs.python.org/3/", 0),
    ("https://react.dev/learn", 0),
    ("https://www.wikipedia.org/", 0),
    ("https://vitbhopal.ac.in/", 0),
    ("https://www.incometax.gov.in/iec/foportal/", 0),
    ("https://uidai.gov.in/", 0),
    ("https://www.irctc.co.in/nget/train-search", 0),
    ("https://www.amazon.in/", 0),
    ("https://www.flipkart.com/", 0),
    ("https://www.axisbank.com/", 0),
    ("https://www.airtel.in/", 0),
    ("https://www.epfindia.gov.in/", 0),
]


def main():
    texts = [item[0] for item in DATASET]
    labels = [item[1] for item in DATASET]

    X_train, X_test, y_train, y_test = train_test_split(
        texts,
        labels,
        test_size=0.30,
        random_state=42,
        stratify=labels,
    )

    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))),
            ("clf", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)

    metrics = {
        "model": "TF-IDF (char_wb 3-5) + LogisticRegression",
        "dataset_note": "Synthetic & public-domain baseline evaluation set (Part 1 academic prototype)",
        "total_samples": len(DATASET),
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
    }

    out_dir = Path(__file__).resolve().parent / "models"
    out_dir.mkdir(parents=True, exist_ok=True)

    model_path = out_dir / "scamgraph_baseline.joblib"
    metrics_path = out_dir / "baseline_metrics.json"

    joblib.dump(pipeline, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print("=== ScamGraph Baseline ML Evaluation ===")
    print(json.dumps(metrics, indent=2))
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, target_names=["benign", "suspicious"], zero_division=0))
    print(f"Saved model to:   {model_path}")
    print(f"Saved metrics to: {metrics_path}")


if __name__ == "__main__":
    main()