from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np


@dataclass
class MatchResult:
    student_id: str
    name: str
    score: float
    source: str
    confidence: float


def normalize_embedding(emb: np.ndarray) -> np.ndarray:
    emb = np.asarray(emb, dtype=np.float32).reshape(-1)
    norm = np.linalg.norm(emb)
    if norm < 1e-12:
        return emb
    return emb / norm


def retrieval_match(
    embedding: np.ndarray, gallery_ids: List[str], gallery_embeddings: np.ndarray, top_k: int = 5
) -> Tuple[Optional[MatchResult], List[Tuple[str, str, float]]]:
    if gallery_embeddings.shape[0] == 0:
        return None, []

    emb = normalize_embedding(embedding)
    sims = gallery_embeddings @ emb
    idxs = np.argsort(-sims)[: min(top_k, len(sims))]
    top = [(gallery_ids[idx], gallery_ids[idx], float(sims[idx])) for idx in idxs]
    best_id, best_name, best_score = top[0]
    return MatchResult(best_id, best_name, best_score, source="retrieval", confidence=best_score), top


def weighted_fusion(
    retrieval_score: float,
    fallback_confidence: Optional[float],
    retrieval_weight: float = 0.65,
    fallback_weight: float = 0.35,
) -> float:
    if fallback_confidence is None:
        return float(retrieval_score)
    return float(retrieval_weight * retrieval_score + fallback_weight * fallback_confidence)
