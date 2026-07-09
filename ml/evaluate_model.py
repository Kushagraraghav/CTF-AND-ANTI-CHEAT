"""Evaluate saved pipeline on a hold-out test split and print/save metrics."""
import json
import os
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    confusion_matrix,
    classification_report,
    roc_auc_score,
)


def _prepare_dataframe(path):
    df = pd.read_csv(path)
    if 'label' not in df.columns:
        raise ValueError('Input CSV must contain a "label" column with 0/1 values')

    df = df.replace({'None': np.nan, 'none': np.nan, 'None ': np.nan})
    for col in df.columns.drop('label'):
        if df[col].dtype == object:
            coerced = pd.to_numeric(df[col], errors='coerce')
            if coerced.notna().mean() > 0.5:
                df[col] = coerced
            else:
                df[col] = df[col].astype('category')
    df['label'] = pd.to_numeric(df['label'], errors='coerce').fillna(0).astype(int)
    return df


def evaluate(input_csv, model_pipeline, out_path='ml/eval_report.json'):
    df = _prepare_dataframe(input_csv)
    X = df.drop(columns=['label'])
    y = df['label']

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y if len(np.unique(y)) > 1 else None
    )

    if not os.path.exists(model_pipeline):
        raise FileNotFoundError(f"Model pipeline not found: {model_pipeline}")

    import joblib

    model = joblib.load(model_pipeline)

    y_pred = model.predict(X_test)
    report = classification_report(y_test, y_pred, output_dict=True)
    cm = confusion_matrix(y_test, y_pred).tolist()

    # try probabilities for ROC-AUC
    try:
        y_prob = model.predict_proba(X_test)[:, 1]
        roc = float(roc_auc_score(y_test, y_prob))
    except Exception:
        roc = None

    metrics = {
        'classification_report': report,
        'confusion_matrix': cm,
        'roc_auc': roc,
    }

    with open(out_path, 'w') as f:
        json.dump(metrics, f, indent=2)

    print('Evaluation summary:')
    print('Confusion matrix:', cm)
    print('ROC AUC:', roc)
    print('Classification report:')
    print(classification_report(y_test, y_pred))


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--input', default='1234.csv')
    parser.add_argument('--model', default='ml/model.pkl')
    parser.add_argument('--out', default='ml/eval_report.json')
    args = parser.parse_args()
    evaluate(args.input, args.model, args.out)
