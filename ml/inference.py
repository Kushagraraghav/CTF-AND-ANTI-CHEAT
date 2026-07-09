"""Lightweight model wrapper for inference inside Flask app.
Loads a saved pipeline (ml/model.pkl) and exposes `predict_frame(frame)`
which returns a probability score [0..1] where higher means likely cheating.
"""
import os
import numpy as np
import pandas as pd
try:
    import joblib
except Exception:
    joblib = None

from ml.extract_features import extract_features_from_frame


class ModelWrapper:
    def __init__(self, model_path='ml/model.pkl'):
        self.model_path = model_path
        self.model = None
        self.loaded = False
        self.numeric_columns = []
        self.categorical_columns = []
        self._load()

    def _load(self):
        if joblib is None:
            return
        if os.path.exists(self.model_path):
            try:
                self.model = joblib.load(self.model_path)
                self.loaded = True
                # try to load metadata for expected columns
                meta_path = self.model_path + '.meta.json'
                if os.path.exists(meta_path):
                    try:
                        import json
                        with open(meta_path, 'r') as f:
                            meta = json.load(f)
                        self.numeric_columns = meta.get('numeric_columns', []) or []
                        self.categorical_columns = meta.get('categorical_columns', []) or []
                    except Exception:
                        self.numeric_columns = []
                        self.categorical_columns = []
            except Exception:
                self.model = None
                self.loaded = False

    def predict_frame(self, frame: np.ndarray) -> float:
        """Return cheating probability 0..1. If no model, return 0.0"""
        if not self.loaded or self.model is None:
            return 0.0
        feats = extract_features_from_frame(frame)
        # Ensure DataFrame contains all columns expected by the training pipeline
        row = {}
        # numeric columns: fill missing with NaN so imputer can handle
        for c in self.numeric_columns:
            row[c] = feats.get(c, np.nan)
        # categorical columns: fill missing sentinel
        for c in self.categorical_columns:
            row[c] = feats.get(c, '__MISSING__')
        # also include any extracted features that were not in meta (best-effort)
        for k, v in feats.items():
            if k not in row:
                row[k] = v
        df = pd.DataFrame([row])
        try:
            prob = self.model.predict_proba(df)[0]
            if len(prob) > 1:
                return float(prob[1])
            return float(prob[0])
        except Exception:
            try:
                pred = self.model.predict(df)[0]
                return float(pred)
            except Exception:
                return 0.0


_global_model = None


def get_model():
    global _global_model
    if _global_model is None:
        _global_model = ModelWrapper()
    return _global_model


if __name__ == '__main__':
    m = ModelWrapper()
    print('Loaded:', m.loaded)
