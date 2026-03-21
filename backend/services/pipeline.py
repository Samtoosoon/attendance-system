from __future__ import annotations

import io
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd
from PIL import Image
from insightface.app import FaceAnalysis

try:
    import onnxruntime as ort
except Exception:
    ort = None

from .fallback_nn import load_fallback_model, predict_fallback, train_fallback_model as train_fb
from .retrieval import MatchResult, normalize_embedding, retrieval_match, weighted_fusion
from .security import session_hash

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
PROJECT_DATA_DIR = ROOT_DIR / "data"
DATA_DIR = BACKEND_DIR / "data"
ENROLLED_DIR = DATA_DIR / "enrolled"
GROUP_PHOTOS_DIR = DATA_DIR / "group_photos"
VIDEOS_DIR = DATA_DIR / "videos"
OUTPUT_DIR = DATA_DIR / "outputs"
MODELS_DIR = BACKEND_DIR / "models"
EMBEDDINGS_PATH = MODELS_DIR / "gallery_embeddings.npy"
FALLBACK_MLP_PATH = MODELS_DIR / "fallback_mlp.joblib"
LABEL_ENCODER_PATH = MODELS_DIR / "label_encoder.joblib"

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


@dataclass
class Gallery:
    ids: List[str]
    embeddings: np.ndarray
    labels: Dict[str, str]
    enrolls: Dict[str, str]


def resolve_data_dir(path_name: str) -> Path:
    backend_path = DATA_DIR / path_name
    if backend_path.exists() and any(backend_path.iterdir()):
        return backend_path
    root_path = PROJECT_DATA_DIR / path_name
    if root_path.exists():
        return root_path
    return backend_path


def image_bytes_to_bgr(img_bytes: bytes) -> np.ndarray:
    img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


def resize_max_side(img: np.ndarray, max_side: int = 1280) -> np.ndarray:
    h, w = img.shape[:2]
    m = max(h, w)
    if m <= max_side:
        return img
    scale = max_side / m
    return cv2.resize(img, (int(w * scale), int(h * scale)))


def extract_face_crop(img_bgr: np.ndarray, bbox: Tuple[int, int, int, int]) -> np.ndarray:
    x1, y1, x2, y2 = [int(v) for v in bbox]
    h, w = img_bgr.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return np.zeros((1, 1, 3), dtype=np.uint8)
    return img_bgr[y1:y2, x1:x2].copy()


def laplacian_blur_score(face_bgr: np.ndarray) -> float:
    gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def estimate_pose_from_landmarks(kps: np.ndarray, bbox: Tuple[int, int, int, int]) -> Dict[str, float]:
    x1, y1, x2, y2 = bbox
    w = max(x2 - x1, 1)
    h = max(y2 - y1, 1)
    if kps is None or len(kps) < 5:
        return {"yaw": 0.0, "pitch": 0.0, "roll": 0.0}
    left_eye, right_eye, nose, mouth_l, mouth_r = kps[:5]
    eye_center = (left_eye + right_eye) / 2.0
    yaw = float(abs((left_eye[0] - right_eye[0]) / max(w, 1)))
    pitch = float(abs((nose[1] - eye_center[1]) / max(h, 1)))
    roll = float(abs((left_eye[1] - right_eye[1]) / max(h, 1)))
    return {"yaw": yaw, "pitch": pitch, "roll": roll}


def face_quality_score(face_crop: np.ndarray, kps: Optional[np.ndarray], bbox: Tuple[int, int, int, int]) -> Dict[str, float]:
    blur = laplacian_blur_score(face_crop)
    pose = estimate_pose_from_landmarks(kps, bbox)
    h, w = face_crop.shape[:2]
    area = float(h * w)
    ar = w / max(h, 1)
    occlusion_penalty = 0.0
    if area < 40 * 40:
        occlusion_penalty += 0.30
    if ar < 0.65 or ar > 1.65:
        occlusion_penalty += 0.15
    blur_norm = min(blur / 200.0, 1.0)
    pose_penalty = min((pose["yaw"] + pose["pitch"] + pose["roll"]) / 0.9, 1.0)
    quality = 0.55 * blur_norm + 0.25 * (1.0 - pose_penalty) + 0.20 * (1.0 - occlusion_penalty)
    quality = float(np.clip(quality, 0.0, 1.0))
    return {"blur": blur, "yaw": pose["yaw"], "pitch": pose["pitch"], "roll": pose["roll"], "quality": quality}


def liveness_proxy(face_crop: np.ndarray) -> float:
    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    blur = cv2.Laplacian(gray, cv2.CV_64F).var()
    return float(np.clip(min(blur / 250.0, 1.0), 0.0, 1.0))


def extract_video_frames(video_path: str, every_n_frames: int = 15, max_frames: int = 80) -> List[np.ndarray]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return []
    frames = []
    idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % every_n_frames == 0:
            frames.append(frame)
            if len(frames) >= max_frames:
                break
        idx += 1
    cap.release()
    return frames


def load_face_app(model_name: str = "buffalo_l"):
    providers = ["CPUExecutionProvider"]
    if ort is not None:
        try:
            if "CUDAExecutionProvider" in ort.get_available_providers():
                providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
        except Exception:
            pass
    app = FaceAnalysis(name=model_name, providers=providers)
    app.prepare(ctx_id=0, det_size=(640, 640))
    return app


def build_gallery(enrolled_dir: Path) -> Gallery:
    ids, labels, enrolls, embs = [], {}, {}, []
    embeddings_cache: Dict[str, Dict[str, object]] = {}

    if not enrolled_dir.exists():
        return Gallery(ids=[], embeddings=np.zeros((0, 512), dtype=np.float32), labels={}, enrolls={})

    face_app = load_face_app()
    for student_dir in sorted([p for p in enrolled_dir.iterdir() if p.is_dir()]):
        student_id = student_dir.name
        per_image = []
        for img_path in sorted(student_dir.rglob("*")):
            if img_path.suffix.lower() not in IMG_EXTS:
                continue
            try:
                img_bgr = image_bytes_to_bgr(img_path.read_bytes())
            except Exception:
                continue
            img_bgr = resize_max_side(img_bgr)
            faces = face_app.get(img_bgr)
            if not faces:
                continue
            faces = sorted(
                faces,
                key=lambda f: float((f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])),
                reverse=True,
            )
            f = faces[0]
            x1, y1, x2, y2 = [int(v) for v in f.bbox]
            crop = extract_face_crop(img_bgr, (x1, y1, x2, y2))
            q = face_quality_score(crop, getattr(f, "kps", None), (x1, y1, x2, y2))["quality"]
            if q < 0.25:
                continue
            per_image.append(normalize_embedding(np.asarray(f.embedding, dtype=np.float32)))

        if not per_image:
            continue

        mean_emb = normalize_embedding(np.mean(np.stack(per_image, axis=0), axis=0))
        parts = student_id.rsplit("_", 1)
        label = parts[0]
        enroll = parts[1] if len(parts) == 2 else ""

        ids.append(student_id)
        labels[student_id] = label
        enrolls[student_id] = enroll
        embs.append(mean_emb)
        embeddings_cache[student_id] = {"label": label, "enroll": enroll, "embedding": mean_emb}

    if embs:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        np.save(EMBEDDINGS_PATH, embeddings_cache)
        return Gallery(ids=ids, embeddings=np.stack(embs, axis=0).astype(np.float32), labels=labels, enrolls=enrolls)

    return Gallery(ids=[], embeddings=np.zeros((0, 512), dtype=np.float32), labels={}, enrolls={})


def decision_for_embedding(
    embedding: np.ndarray,
    gallery: Gallery,
    model,
    label_encoder,
    t1: float,
    t2: float,
    top_k: int,
) -> Tuple[str, Optional[MatchResult], float]:
    retrieval_result, _ = retrieval_match(embedding, gallery.ids, gallery.embeddings, top_k=top_k)
    if retrieval_result is None:
        return "UNKNOWN", None, 0.0
    if retrieval_result.score >= t1:
        return retrieval_result.student_id, retrieval_result, retrieval_result.score

    fb = predict_fallback(embedding, model, label_encoder)
    if fb is not None:
        fused = weighted_fusion(retrieval_result.score, fb.confidence)
        if fused >= t2:
            if fb.confidence >= retrieval_result.score:
                return fb.student_id, fb, fused
            return retrieval_result.student_id, retrieval_result, fused
        return "UNKNOWN", fb if fb.confidence >= retrieval_result.score else retrieval_result, fused
    if retrieval_result.score >= t2:
        return retrieval_result.student_id, retrieval_result, retrieval_result.score
    return "UNKNOWN", retrieval_result, retrieval_result.score


def process_pipeline(
    session_id: str,
    hash_salt: str = "attendance_salt",
    t1: float = 0.45,
    t2: float = 0.55,
    quality_threshold: float = 0.35,
    top_k: int = 5,
    liveness_threshold: float = 0.10,
):
    for path in [DATA_DIR, ENROLLED_DIR, GROUP_PHOTOS_DIR, VIDEOS_DIR, OUTPUT_DIR, MODELS_DIR]:
        path.mkdir(parents=True, exist_ok=True)

    enrolled_dir = resolve_data_dir("enrolled")
    group_dir = resolve_data_dir("group_photos")
    videos_dir = resolve_data_dir("videos")

    face_app = load_face_app()
    gallery = build_gallery(enrolled_dir)
    model, label_encoder = load_fallback_model(FALLBACK_MLP_PATH, LABEL_ENCODER_PATH)

    records = []
    evidence: Dict[str, List[float]] = {}
    evidence_meta: Dict[str, Dict[str, int]] = {}

    def add_evidence(student_id: str, score: float, source: str):
        if student_id == "UNKNOWN":
            return
        evidence.setdefault(student_id, []).append(float(score))
        evidence_meta.setdefault(student_id, {"hits": 0, "retrieval_hits": 0, "fallback_hits": 0})
        evidence_meta[student_id]["hits"] += 1
        if source == "retrieval":
            evidence_meta[student_id]["retrieval_hits"] += 1
        else:
            evidence_meta[student_id]["fallback_hits"] += 1

    image_paths = [p for p in sorted(group_dir.glob("*")) if p.suffix.lower() in IMG_EXTS]
    video_paths = [p for p in sorted(videos_dir.glob("*")) if p.suffix.lower() in VIDEO_EXTS]

    for img_path in image_paths:
        img_bgr = resize_max_side(image_bytes_to_bgr(img_path.read_bytes()))
        faces = face_app.get(img_bgr)
        for face in faces:
            x1, y1, x2, y2 = [int(v) for v in face.bbox]
            crop = extract_face_crop(img_bgr, (x1, y1, x2, y2))
            q = face_quality_score(crop, getattr(face, "kps", None), (x1, y1, x2, y2))
            if q["quality"] < quality_threshold:
                continue
            live = liveness_proxy(crop)
            if live < liveness_threshold:
                continue
            emb = normalize_embedding(np.asarray(face.embedding, dtype=np.float32))
            final_id, match, fused_score = decision_for_embedding(emb, gallery, model, label_encoder, t1, t2, top_k)
            if final_id != "UNKNOWN":
                add_evidence(final_id, fused_score, match.source if match else "retrieval")
            records.append(
                {
                    "media_type": "image",
                    "media_id": img_path.name,
                    "student_id": final_id,
                    "match_source": match.source if match else "none",
                    "retrieval_score": match.score if match else None,
                    "fused_score": fused_score,
                    "quality": q["quality"],
                    "blur": q["blur"],
                    "yaw": q["yaw"],
                    "pitch": q["pitch"],
                    "roll": q["roll"],
                    "liveness": live,
                    "timestamp": pd.Timestamp.now().isoformat(),
                }
            )

    for vid_path in video_paths:
        frames = extract_video_frames(str(vid_path), every_n_frames=15, max_frames=80)
        for frame_idx, frame_bgr in enumerate(frames):
            frame_bgr = resize_max_side(frame_bgr)
            faces = face_app.get(frame_bgr)
            for face in faces:
                x1, y1, x2, y2 = [int(v) for v in face.bbox]
                crop = extract_face_crop(frame_bgr, (x1, y1, x2, y2))
                q = face_quality_score(crop, getattr(face, "kps", None), (x1, y1, x2, y2))
                if q["quality"] < quality_threshold:
                    continue
                live = liveness_proxy(crop)
                if live < liveness_threshold:
                    continue
                emb = normalize_embedding(np.asarray(face.embedding, dtype=np.float32))
                final_id, match, fused_score = decision_for_embedding(emb, gallery, model, label_encoder, t1, t2, top_k)
                if final_id != "UNKNOWN":
                    add_evidence(final_id, fused_score, match.source if match else "retrieval")
                records.append(
                    {
                        "media_type": "video",
                        "media_id": vid_path.name,
                        "frame_idx": frame_idx,
                        "student_id": final_id,
                        "match_source": match.source if match else "none",
                        "retrieval_score": match.score if match else None,
                        "fused_score": fused_score,
                        "quality": q["quality"],
                        "blur": q["blur"],
                        "yaw": q["yaw"],
                        "pitch": q["pitch"],
                        "roll": q["roll"],
                        "liveness": live,
                        "timestamp": pd.Timestamp.now().isoformat(),
                    }
                )

    attendance_rows = []
    now_iso = pd.Timestamp.now().isoformat()
    for sid, scores in evidence.items():
        avg_score = float(np.mean(scores))
        max_score = float(np.max(scores))
        final_score = float(0.6 * avg_score + 0.4 * max_score)
        present = final_score >= t2 and len(scores) >= 1
        attendance_rows.append(
            {
                "student_id": sid,
                "name": gallery.labels.get(sid, sid),
                "enrollment_no": gallery.enrolls.get(sid, ""),
                "status": "PRESENT" if present else "ABSENT",
                "evidence_count": len(scores),
                "avg_score": avg_score,
                "max_score": max_score,
                "confidence": final_score,
                "retrieval_hits": evidence_meta[sid]["retrieval_hits"],
                "fallback_hits": evidence_meta[sid]["fallback_hits"],
                "record_hash": session_hash(sid, session_id=session_id, timestamp=now_iso, salt=hash_salt),
                "timestamp": now_iso,
            }
        )

    attendance_df = pd.DataFrame(attendance_rows)
    if not attendance_df.empty:
        attendance_df = attendance_df.sort_values(["status", "confidence"], ascending=[False, False])
    records_df = pd.DataFrame(records)

    attendance_out = OUTPUT_DIR / "attendance.csv"
    records_out = OUTPUT_DIR / "records.csv"
    attendance_df.to_csv(attendance_out, index=False)
    records_df.to_csv(records_out, index=False)

    summary = {
        "session_id": session_id,
        "total": int(len(attendance_df)),
        "present": int((attendance_df["status"] == "PRESENT").sum()) if not attendance_df.empty else 0,
        "absent": int((attendance_df["status"] == "ABSENT").sum()) if not attendance_df.empty else 0,
        "records": int(len(records_df)),
        "timestamp": now_iso,
    }

    return {
        "attendance": attendance_df.to_dict(orient="records"),
        "records": records_df.to_dict(orient="records"),
        "summary": summary,
    }


def train_fallback_model() -> bool:
    enrolled_dir = resolve_data_dir("enrolled")
    _ = build_gallery(enrolled_dir)
    return train_fb(EMBEDDINGS_PATH, FALLBACK_MLP_PATH)
