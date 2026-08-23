# backend/ml/train_risk_model.py
#
# Reproduces the run that worked for you: SimpleImputer (keeps all rows,
# no dropna), RandomForest trained directly on string risk labels
# (no LabelEncoder needed - sklearn handles string classes fine).
#
# python ml/train_risk_model.py

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, accuracy_score
import joblib
import os

DATA_PATH = os.getenv("IBTRACS_CSV", "ml/data/ibtracs.NI.list.v04r01.csv")
MODEL_OUT = os.path.join(os.path.dirname(__file__), "risk_model.joblib")

FEATURES = ["USA_WIND", "USA_PRES", "LAT", "LON", "DIST2LAND", "STORM_SPEED", "STORM_DIR"]

# Derived from your own SSHS value_counts -> matches your LOW/MODERATE/HIGH/EXTREME
# totals exactly (54267 / 7299 / 913 / 370):
#   -5,-4,-3,-1 -> LOW        (not-tropical / unknown / tropical depression grades)
#    0,1        -> MODERATE   (tropical storm / cat 1)
#    2,3        -> HIGH       (cat 2-3)
#    4,5        -> EXTREME    (cat 4-5)
SSHS_TO_RISK = {
    -5: "LOW", -4: "LOW", -3: "LOW", -2: "LOW", -1: "LOW",
    0: "MODERATE", 1: "MODERATE",
    2: "HIGH", 3: "HIGH",
    4: "EXTREME", 5: "EXTREME",
}


def main():
    print("Loading IBTrACS dataset...")
    df = pd.read_csv(DATA_PATH, low_memory=False)
    print(f"Dataset shape: {df.shape}")

    # USA_SSHS is required to build the label - drop only rows missing that
    df["USA_SSHS"] = pd.to_numeric(df["USA_SSHS"], errors="coerce")
    df = df.dropna(subset=["USA_SSHS"])
    df["RISK_CLASS"] = df["USA_SSHS"].astype(int).map(SSHS_TO_RISK)
    df = df.dropna(subset=["RISK_CLASS"])

    print("\nRisk distribution:")
    print(df["RISK_CLASS"].value_counts())

    X_raw = df[FEATURES].apply(pd.to_numeric, errors="coerce")
    y = df["RISK_CLASS"]

    imputer = SimpleImputer(strategy="median")
    X = imputer.fit_transform(X_raw)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"\nTraining samples: {len(X_train)}")
    print(f"Testing samples: {len(X_test)}")

    print("\nTraining Random Forest...")
    model = RandomForestClassifier(
        n_estimators=300, max_depth=14, class_weight="balanced", random_state=42, n_jobs=-1
    )
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    print("\n================================")
    print("MODEL RESULTS")
    print("================================")
    print(f"Accuracy: {accuracy_score(y_test, preds):.4f}")
    print("\nClassification Report:")
    print(classification_report(y_test, preds))

    joblib.dump(
        {"model": model, "imputer": imputer, "features": FEATURES, "classes": list(model.classes_)},
        MODEL_OUT,
    )
    print("\n================================")
    print("MODEL SAVED")
    print("================================")
    print(f"Path: {MODEL_OUT}")
    print(f"Classes: {list(model.classes_)}")


if __name__ == "__main__":
    main()