from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from services.supabase_client import supabase
from services.link_service import get_link_by_id
from services.gemini_service import (
    is_gemini_available,
    analyze_telemetry,
    generate_evidentiary_report,
    generate_isp_subpoena,
    chat_copilot,
    generate_bait_preview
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
        "primary_model": "gemini-2.5-flash"
    }


@router.post("/analyze-log/{log_id}")
async def analyze_log(log_id: str):
    """Fetches a log entry from Supabase and returns AI forensic threat evaluation."""
    try:
        res = supabase.table("tracking_logs").select("*").eq("id", log_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Tracking log not found.")
        log_entry = res.data[0]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database lookup error: {str(e)}")

    analysis = analyze_telemetry(log_entry)
    return analysis


@router.post("/dossier/{log_id}")
async def generate_dossier_report(log_id: str):
    """Generates a formal law enforcement digital forensics evidentiary report."""
    try:
        res = supabase.table("tracking_logs").select("*").eq("id", log_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Log entry not found.")
        log_entry = res.data[0]

        link_info = None
        if log_entry.get("link_id"):
            link_info = get_link_by_id(log_entry["link_id"])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database lookup error: {str(e)}")

    report_markdown = generate_evidentiary_report(log_entry, link_info)
    return {"log_id": log_id, "dossier": report_markdown}


@router.post("/subpoena/{log_id}")
async def generate_subpoena_draft(log_id: str):
    """Generates an official ISP Preservation & Subpoena Notice draft."""
    try:
        res = supabase.table("tracking_logs").select("*").eq("id", log_id).execute()
        if not res.data:
            raise HTTPException(status_code=404, detail="Log entry not found.")
        log_entry = res.data[0]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database lookup error: {str(e)}")

    subpoena_markdown = generate_isp_subpoena(log_entry)
    return {"log_id": log_id, "subpoena_draft": subpoena_markdown}


@router.post("/copilot")
async def copilot_chat(req: CopilotRequest):
    """Interactive Cyber Copilot AI endpoint for querying tracking logs."""
    try:
        query_builder = supabase.table("tracking_logs").select("*").order("created_at", desc=True)
        if req.link_id:
            query_builder = query_builder.eq("link_id", req.link_id)

        res = query_builder.limit(30).execute()
        logs_context = res.data or []
    except Exception as e:
        logs_context = []

    answer = chat_copilot(req.query, logs_context, req.history)
    return {"query": req.query, "answer": answer}


@router.post("/generate-bait")
async def generate_bait(req: BaitRequest):
    """Generates custom decoy title, headline, and bait metadata for lure links."""
    bait_data = generate_bait_preview(req.case_title, req.decoy_category)
    return bait_data
