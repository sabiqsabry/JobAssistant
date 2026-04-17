from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import MAX_JOBS, MIN_JOBS, OUTPUTS_DIR, UPLOADS_DIR
from app.models import GuidedApplyRequest, Job, RunRequest, SessionResult, UploadedCV
from app.services.ai_client import AIClient
from app.services.apply_runner import ApplyRunner
from app.services.cover_letter import CoverLetterService
from app.services.cv_parser import CVParser
from app.services.job_sources import JobSources
from app.services.matcher import Matcher
from app.services.session_manager import SessionManager
from app.services.tailor import TailorService

app = FastAPI(title="Job Assistant", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

CV_STORE: dict[str, dict] = {}


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/upload-cv", response_model=UploadedCV)
async def upload_cv(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF CV uploads are supported.")

    cv_id = uuid.uuid4().hex[:12]
    filename = f"{cv_id}-{file.filename}"
    path = UPLOADS_DIR / filename

    with path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    text = CVParser.extract_pdf_text(path)
    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from this PDF.")

    roles = CVParser.guess_roles(text)
    contact = CVParser.guess_contact(text)

    CV_STORE[cv_id] = {
        "path": str(path),
        "filename": file.filename,
        "text": text,
        "roles": roles,
        "contact": contact,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }

    return UploadedCV(
        cv_id=cv_id,
        filename=file.filename,
        extracted_text_preview=text[:350],
    )


@app.get("/api/cv/{cv_id}")
def get_cv(cv_id: str):
    data = CV_STORE.get(cv_id)
    if not data:
        raise HTTPException(status_code=404, detail="CV not found")
    return {
        "cv_id": cv_id,
        "filename": data["filename"],
        "roles": data["roles"],
        "contact": data["contact"],
        "preview": data["text"][:500],
    }


@app.post("/api/run-session", response_model=SessionResult)
def run_session(req: RunRequest):
    cv_data = CV_STORE.get(req.cv_id)
    if not cv_data:
        raise HTTPException(status_code=404, detail="Upload a CV first.")

    jobs_count = max(MIN_JOBS, min(MAX_JOBS, req.jobs_count))
    roles = req.target_roles or cv_data["roles"]

    jobs = JobSources.fetch_all(roles=roles, per_role_limit=35)
    if not jobs:
        raise HTTPException(status_code=503, detail="No jobs could be sourced right now.")

    ranked = Matcher.rank_jobs(
        jobs=jobs,
        cv_text=cv_data["text"],
        target_roles=roles,
        top_k=jobs_count,
        location_hint=req.location,
    )

    ai_client = AIClient(api_key=req.openai_api_key, model=req.openai_model)
    tailor_service = TailorService(ai_client=ai_client)
    cover_letter_service = CoverLetterService(ai_client=ai_client)

    session_id, session_dir = SessionManager.new_session_dir()
    tailored = []
    cover_letters = []

    for i, job in enumerate(ranked, start=1):
        tailored_cv = tailor_service.tailor_cv(
            cv_text=cv_data["text"],
            job=job,
            output_dir=session_dir,
            idx=i,
            export_pdf=req.export_pdf,
        )
        tailored.append(tailored_cv)

        if req.include_cover_letters:
            cover_letter = cover_letter_service.create_letter(
                cv_text=cv_data["text"],
                job=job,
                output_dir=session_dir,
                idx=i,
                export_pdf=req.export_pdf,
            )
            cover_letters.append(cover_letter)

    csv_filename = SessionManager.save_jobs_csv(session_dir=session_dir, jobs=ranked)
    SessionManager.save_manifest(
        session_dir=session_dir,
        jobs=ranked,
        tailored=tailored,
        cover_letters=cover_letters,
        csv_filename=csv_filename,
        original_cv_path=cv_data["path"],
    )

    return SessionResult(
        session_id=session_id,
        created_at=datetime.now(timezone.utc),
        jobs=ranked,
        tailored_cvs=tailored,
        cover_letters=cover_letters,
        csv_filename=csv_filename,
        original_cv_path=cv_data["path"],
    )


@app.get("/api/session/{session_id}")
def get_session(session_id: str):
    try:
        return SessionManager.load_manifest(session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")


@app.post("/api/run-guided-apply")
def run_guided_apply(req: GuidedApplyRequest):
    try:
        manifest = SessionManager.load_manifest(req.session_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")

    jobs = manifest.get("jobs", [])
    if not jobs:
        raise HTTPException(status_code=400, detail="No jobs in this session.")

    mode = req.mode.lower().strip()
    if mode not in {"open_only", "autofill"}:
        raise HTTPException(status_code=400, detail="mode must be open_only or autofill")

    jobs_count = max(1, min(20, req.max_jobs))
    selected_jobs = [Job.model_validate(item) for item in jobs[:jobs_count]]

    cv_map: dict[str, str] = {}
    if req.cv_file_type == "tailored":
        by_job = {item["job_id"]: item for item in manifest.get("tailored_cvs", [])}
        for job in selected_jobs:
            cv_item = by_job.get(job.id)
            if not cv_item:
                continue
            preferred = cv_item.get("pdf_filename") or cv_item.get("markdown_filename")
            if preferred:
                cv_map[job.id] = str((OUTPUTS_DIR / req.session_id / preferred).resolve())
    else:
        original = manifest.get("original_cv_path")
        if original:
            for job in selected_jobs:
                cv_map[job.id] = original

    runner = ApplyRunner()
    try:
        result = runner.run(
            session_id=req.session_id,
            jobs=selected_jobs,
            profile=req.profile,
            mode=mode,
            cv_map=cv_map,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return result.model_dump()


@app.get("/files/{session_id}/{filename}")
def get_output_file(session_id: str, filename: str):
    base = (OUTPUTS_DIR / session_id).resolve()
    target = (base / filename).resolve()
    if not str(target).startswith(str(base)):
        raise HTTPException(status_code=400, detail="Invalid path")
    if not target.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(target)


@app.get("/api/health")
def health():
    return {"ok": True}
