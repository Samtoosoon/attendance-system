from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from backend.services.pipeline import (
    DATA_DIR,
    ENROLLED_DIR,
    GROUP_PHOTOS_DIR,
    OUTPUT_DIR,
    VIDEOS_DIR,
    process_pipeline,
    train_fallback_model,
)

app = FastAPI(title="CBIR Attendance API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for folder in [DATA_DIR, ENROLLED_DIR, GROUP_PHOTOS_DIR, VIDEOS_DIR, OUTPUT_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


def _sanitize_filename(name: str) -> str:
    return name.replace("\\", "_").replace("/", "_")


def _safe_unique_path(base_dir: Path, relative_path: str) -> Path:
    relative = Path(relative_path)
    parts = [_sanitize_filename(part) for part in relative.parts if part not in {"..", ".", ""}]
    dest = base_dir.joinpath(*parts)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    i = 1
    while True:
        candidate = dest.with_name(f"{stem}_{i}{suffix}")
        if not candidate.exists():
            return candidate
        i += 1


def _save_upload(upload_file: UploadFile, destination: Path) -> Path:
    with destination.open("wb") as buffer:
        shutil.copyfileobj(upload_file.file, buffer)
    return destination


@app.get("/")
def root():
    return {
        "message": "CBIR Attendance API is running",
        "endpoints": [
            "POST /upload/enrolled",
            "POST /upload/group-photos",
            "POST /upload/video",
            "POST /process",
            "GET /attendance.csv",
            "GET /records.csv",
        ],
    }


@app.post("/upload/enrolled")
async def upload_enrolled(
    files: List[UploadFile] = File(...),
    relative_paths_json: Optional[str] = Form(None),
):
    if not files:
        raise HTTPException(status_code=400, detail="No enrolled files uploaded")

    path_map = {}
    if relative_paths_json:
        try:
            path_map = json.loads(relative_paths_json)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid relative_paths_json: {exc}") from exc

    saved = []
    for file in files:
        requested_path = path_map.get(file.filename, file.filename)
        if "/" not in requested_path and "\\" not in requested_path:
            requested_path = f"unassigned/{requested_path}"
        dest = _safe_unique_path(ENROLLED_DIR, requested_path)
        saved.append(str(_save_upload(file, dest)))

    return {"status": "ok", "saved": saved, "count": len(saved)}


@app.post("/upload/group-photos")
async def upload_group_photos(files: List[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="No group photos uploaded")
    saved = []
    for file in files:
        dest = _safe_unique_path(GROUP_PHOTOS_DIR, _sanitize_filename(file.filename))
        saved.append(str(_save_upload(file, dest)))
    return {"status": "ok", "saved": saved, "count": len(saved)}


@app.post("/upload/video")
async def upload_video(file: UploadFile = File(...)):
    if not file:
        raise HTTPException(status_code=400, detail="No video uploaded")
    dest = _safe_unique_path(VIDEOS_DIR, _sanitize_filename(file.filename))
    path = _save_upload(file, dest)
    return {"status": "ok", "saved": str(path)}


@app.post("/process")
async def process_attendance(
    session_id: str = Form("class_session_001"),
    hash_salt: str = Form("attendance_salt"),
    t1: float = Form(0.45),
    t2: float = Form(0.55),
    quality_threshold: float = Form(0.35),
    top_k: int = Form(5),
    liveness_threshold: float = Form(0.10),
):
    try:
        result = process_pipeline(
            session_id=session_id,
            hash_salt=hash_salt,
            t1=t1,
            t2=t2,
            quality_threshold=quality_threshold,
            top_k=top_k,
            liveness_threshold=liveness_threshold,
        )
        return JSONResponse(content=result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Processing failed: {exc}") from exc


@app.get("/attendance.csv")
def download_attendance_csv():
    path = OUTPUT_DIR / "attendance.csv"
    if not path.exists():
        raise HTTPException(status_code=404, detail="attendance.csv not found. Run /process first.")
    return FileResponse(path=str(path), filename="attendance.csv", media_type="text/csv")


@app.get("/records.csv")
def download_records_csv():
    path = OUTPUT_DIR / "records.csv"
    if not path.exists():
        raise HTTPException(status_code=404, detail="records.csv not found. Run /process first.")
    return FileResponse(path=str(path), filename="records.csv", media_type="text/csv")


@app.post("/train-fallback")
def train_fallback():
    try:
        trained = train_fallback_model()
        return {"status": "ok", "trained": trained}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Fallback training failed: {exc}") from exc
