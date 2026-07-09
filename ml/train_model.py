"""Train a simple classifier on extracted features (CSV) and save model.

Usage:
  python ml/train_model.py --input features.csv --output ml/model.pkl
"""
import argparse
import json
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
import joblib


def _prepare_dataframe(path):
    df = pd.read_csv(path)
    if 'label' not in df.columns:
        raise ValueError('Input CSV must contain a "label" column with 0/1 values')

    # normalize obvious textual NaNs
    df = df.replace({'None': np.nan, 'none': np.nan, 'None ': np.nan})

    # Decide which object columns are numeric-like vs categorical
    for col in df.columns.drop('label'):
        if df[col].dtype == object:
            coerced = pd.to_numeric(df[col], errors='coerce')
            # if majority convert to numeric, use numeric
            if coerced.notna().mean() > 0.5:
                df[col] = coerced
            else:
                df[col] = df[col].astype('category')

    # Ensure label is numeric
    df['label'] = pd.to_numeric(df['label'], errors='coerce').fillna(0).astype(int)
    return df


def train(input_csv, output_model):
    df = _prepare_dataframe(input_csv)

    X = df.drop(columns=['label'])
    y = df['label']

    # Split with stratify to keep label distribution
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y if len(np.unique(y)) > 1 else None
    )

    # Build preprocessing: numeric imputer, categorical one-hot
    numeric_cols = X.select_dtypes(include=[np.number]).columns.tolist()
    categorical_cols = X.select_dtypes(include=['category', 'object']).columns.tolist()

    num_pipeline = Pipeline([('imputer', SimpleImputer(strategy='median'))])
    cat_pipeline = Pipeline([
        ('imputer', SimpleImputer(strategy='constant', fill_value='__MISSING__')),
        ('ohe', OneHotEncoder(handle_unknown='ignore')),
    ])

    preproc = ColumnTransformer(
        transformers=[
            ('num', num_pipeline, numeric_cols),
            ('cat', cat_pipeline, categorical_cols),
        ], remainder='drop'
    )

    clf = Pipeline([
        ('preproc', preproc),
        ('clf', RandomForestClassifier(n_estimators=200, class_weight='balanced', random_state=42))
    ])

    clf.fit(X_train, y_train)
    acc = clf.score(X_test, y_test)
    print(f"Test accuracy: {acc:.3f}")

    # Save the pipeline (includes preprocessing + model)
    joblib.dump(clf, output_model)
    # Also save the feature names used for training for transparency
    meta = {
        'numeric_columns': numeric_cols,
        'categorical_columns': categorical_cols,
        'input_csv': input_csv,
    }
    meta_path = output_model + '.meta.json'
    with open(meta_path, 'w') as f:
        json.dump(meta, f)
    print(f"Model saved to {output_model} (meta: {meta_path})")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True, help='CSV with features + label')
    parser.add_argument('--output', default='ml/model.pkl', help='Output model path')
    args = parser.parse_args()
    train(args.input, args.output)
