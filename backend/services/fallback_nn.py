from __future__ import annotations

from pathlib import Path
from typing import Optional

import joblib
import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from .retrieval import MatchResult, normalize_embedding


def load_fallback_model(model_path: Path, labels_path: Path):
    if model_path.exists():
        bundle = joblib.load(model_path)
        if isinstance(bundle, dict) and "model" in bundle:
            return bundle, None

    if model_path.exists() and labels_path.exists():
        clf = joblib.load(model_path)
        le = joblib.load(labels_path)
        return clf, le

    return None, None


def predict_fallback(embedding: np.ndarray, model, label_encoder) -> Optional[MatchResult]:
    if model is None:
        return None

    emb = normalize_embedding(embedding).reshape(1, -1)

    if isinstance(model, dict):
        clf = model.get("model")
        scaler = model.get("scaler")
        if clf is None or scaler is None:
            return None
        probs = clf.predict_proba(scaler.transform(emb))[0]
        idx = int(np.argmax(probs))
        label = str(clf.classes_[idx])
        conf = float(probs[idx])
        return MatchResult(student_id=label, name=label, score=conf, source="fallback", confidence=conf)

    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(emb)[0]
        idx = int(np.argmax(probs))
        conf = float(probs[idx])
        pred_enc = model.predict(emb)[0]
        pred_label = label_encoder.inverse_transform([pred_enc])[0] if label_encoder is not None else str(pred_enc)
        return MatchResult(student_id=str(pred_label), name=str(pred_label), score=conf, source="fallback", confidence=conf)

    return None


def train_fallback_model(embeddings_path: Path, model_path: Path) -> bool:
    if not embeddings_path.exists():
        return False
    data = np.load(embeddings_path, allow_pickle=True).item()
    if not data:
        return False
    X = []
    y = []
    for student_id, payload in data.items():
        emb = payload.get("embedding")
        if emb is None:
            continue
        X.append(np.asarray(emb, dtype=np.float32))
        y.append(str(student_id))
    if not X:
        return False

    X = np.stack(X, axis=0)
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    clf = MLPClassifier(hidden_layer_sizes=(128,), max_iter=500, random_state=42)
    clf.fit(Xs, np.array(y))

    model_path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {"model": clf, "scaler": scaler, "classes": clf.classes_.tolist()}
    joblib.dump(bundle, model_path)
    return True
