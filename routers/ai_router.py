from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict

from services.local_db import get_log_by_id, get_recent_logs
from services.link_service import get_link_by_id
from services.gemini_service import (
    is_gemini_available,
    analyze_telemetry,
    generate_evidentiary_report,
    generate_isp_subpoena,
    chat_copilot,
    generate_bait_preview,
)

router = APIRouter(prefix="/api/ai", tags=["Gemini AI"])


class CopilotRequest(BaseModel):
    query: str
    link_id: Optional[str] = None
    case_id: Optional[str] = None
    history: Optional[List[Dict[str, str]]] = []


class BaitRequest(BaseModel):
    case_title: str
    decoy_category: str = "Courier Delivery"


@router.get("/status")
def ai_status():
    """Returns the operational status of Gemini AI integration."""
    return {
        "active": is_gemini_available(),
        "provider": "Google Gemini AI",
        "primary_model": "gemini-2.5-flash",
    }


def _fetch_log_or_404(log_id: str) -> Dict:
    try:
        log_entry = get_log_by_id(log_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database lookup error: {str(e)}")
    if not log_entry:
        raise HTTPException(status_code=404, detail="Tracking log not found.")
    return log_entry


@router.post("/analyze-log/{log_id}")
async def analyze_log(log_id: str):
    """Fetches a log entry from local DB and returns AI forensic threat evaluation."""
    log_entry = _fetch_log_or_404(log_id)
    return analyze_telemetry(log_entry)


@router.post("/dossier/{log_id}")
async def generate_dossier_report(log_id: str):
    """Generates a formal law enforcement digital forensics evidentiary report."""
    log_entry = _fetch_log_or_404(log_id)
    link_info = None
    if log_entry.get("link_id"):
        link_info = get_link_by_id(log_entry["link_id"])

    report_markdown = generate_evidentiary_report(log_entry, link_info)
    return {"log_id": log_id, "dossier": report_markdown}


@router.post("/subpoena/{log_id}")
async def generate_subpoena_draft(log_id: str):
    """Generates an official ISP Preservation & Subpoena Notice draft."""
    log_entry = _fetch_log_or_404(log_id)
    subpoena_markdown = generate_isp_subpoena(log_entry)
    return {"log_id": log_id, "subpoena_draft": subpoena_markdown}


@router.post("/copilot")
async def copilot_chat(req: CopilotRequest):
    """Interactive Cyber Copilot AI endpoint for querying tracking logs."""
    try:
        logs_context = get_recent_logs(link_id=req.link_id, limit=30)
    except Exception:
        logs_context = []

    answer = chat_copilot(req.query, logs_context, req.history)
    return {"query": req.query, "answer": answer}


@router.post("/generate-bait")
async def generate_bait(req: BaitRequest):
    """Generates custom decoy title, headline, and bait metadata for lure links."""
    return generate_bait_preview(req.case_title, req.decoy_category)
