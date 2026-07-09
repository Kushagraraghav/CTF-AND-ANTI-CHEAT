"""Hyperparameter tuning for candidate models.
Saves best pipeline to output path.
"""
import json
import os
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, RandomizedSearchCV
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from scipy.stats import randint, uniform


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


def build_preproc(X):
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
    return preproc, numeric_cols, categorical_cols


def tune(input_csv, out_model='ml/best_model.pkl', n_iter=24, cv=3, random_state=42):
    df = _prepare_dataframe(input_csv)
    X = df.drop(columns=['label'])
    y = df['label']

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=random_state, stratify=y if len(np.unique(y)) > 1 else None
    )

    preproc, numeric_cols, categorical_cols = build_preproc(X_train)

    candidates = []

    # RandomForest pipeline and search space
    rf_pipe = Pipeline([
        ('preproc', preproc),
        ('clf', RandomForestClassifier(random_state=random_state, class_weight='balanced'))
    ])
    rf_param = {
        'clf__n_estimators': randint(50, 500),
        'clf__max_depth': randint(3, 30),
        'clf__min_samples_split': randint(2, 20),
        'clf__min_samples_leaf': randint(1, 10),
    }
    candidates.append(('RandomForest', rf_pipe, rf_param))

    # HistGradientBoosting pipeline and search space
    hgb_pipe = Pipeline([
        ('preproc', preproc),
        ('clf', HistGradientBoostingClassifier(random_state=random_state))
    ])
    hgb_param = {
        'clf__learning_rate': uniform(0.01, 0.3),
        'clf__max_iter': randint(50, 400),
        'clf__max_depth': randint(3, 30),
        'clf__min_samples_leaf': randint(1, 20),
    }
    candidates.append(('HistGB', hgb_pipe, hgb_param))

    best_score = -1.0
    best_model = None
    best_name = None
    results = {}

    import joblib

    for name, pipe, params in candidates:
        print(f"Tuning {name}...")
        rs = RandomizedSearchCV(pipe, params, n_iter=n_iter, cv=cv, scoring='f1', n_jobs=-1, random_state=random_state, verbose=1)
        rs.fit(X_train, y_train)
        print(f"{name} best f1: {rs.best_score_:.4f} (params: {rs.best_params_})")
        results[name] = {
            'best_score': float(rs.best_score_),
            'best_params': str(rs.best_params_),
        }
        if rs.best_score_ > best_score:
            best_score = rs.best_score_
            best_model = rs.best_estimator_
            best_name = name

    if best_model is None:
        raise RuntimeError('No model selected')

    os.makedirs(os.path.dirname(out_model) or '.', exist_ok=True)
    joblib.dump(best_model, out_model)
    meta = {'best_name': best_name, 'best_score': float(best_score), 'results': results, 'numeric_columns': numeric_cols, 'categorical_columns': categorical_cols}
    with open(out_model + '.meta.json', 'w') as f:
        json.dump(meta, f, indent=2)
    print(f"Saved best model ({best_name}) to {out_model}")


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--input', default='1234.csv')
    parser.add_argument('--out', default='ml/best_model.pkl')
    parser.add_argument('--iters', type=int, default=24)
    parser.add_argument('--cv', type=int, default=3)
    args = parser.parse_args()
    tune(args.input, args.out, n_iter=args.iters, cv=args.cv)
