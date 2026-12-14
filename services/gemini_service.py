import os
import json
import logging
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()


def _get_genai_client():
    """Initializes and returns GenAI client if API key is present."""
    if not GEMINI_API_KEY:
        return None
    try:
        from google import genai
        return genai.Client(api_key=GEMINI_API_KEY)
    except Exception as e:
        logger.error(f"Failed to initialize google-genai client: {e}")
        return None


def is_gemini_available() -> bool:
    """Check if Gemini API key is configured."""
    return bool(GEMINI_API_KEY)


def analyze_telemetry(log_entry: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyzes raw tracking log telemetry using Gemini AI.
    Returns structured forensic evaluation including threat level, anomalies, and recommendations.
    """
    client = _get_genai_client()
    if not client:
        return _fallback_analysis(log_entry, "Gemini API Key is missing or invalid.")

    # Sanitize & compact log entry for prompt
    cleaned_log = {k: v for k, v in log_entry.items() if v is not None and v != ""}
    
    prompt = f"""
You are an expert Cyber Forensics and Threat Intelligence Analyst assisting law enforcement.
Analyze the following device & IP tracking log collected from a suspect device:

LOG TELEMETRY:
{json.dumps(cleaned_log, indent=2, default=str)}

Perform a comprehensive forensic examination and output MUST BE VALID JSON ONLY with this exact schema:
{{
  "threat_level": "LOW" | "MEDIUM" | "HIGH" | "CRITICAL",
  "risk_score": <integer 0 to 100>,
  "summary": "<1-2 sentence executive forensic summary>",
  "anomalies": [
    "<anomaly 1, e.g., Timezone offset mismatch vs IP country>",
    "<anomaly 2, e.g., WebGL renderer indicates VM/Headless browser>",
    "<anomaly 3, e.g., Potential VPN/Proxy or Tor usage>"
  ],
  "device_fingerprint_insights": [
    "<insight 1 about exact device hardware, GPU, or OS authenticity>",
    "<insight 2 about battery, screen specs, or connection type>"
  ],
  "location_verdict": "<Analysis of GPS vs IP Geolocation accuracy and potential spoofing>",
  "recommendations": [
    "<Actionable step 1 for investigators>",
    "<Actionable step 2 for investigators>"
  ]
}}
Do NOT output markdown formatting like ```json. Output raw valid JSON only.
"""

    try:
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=prompt
        )
        text = response.text.strip()
        # Clean potential markdown wrapping
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        
        parsed = json.loads(text)
        parsed["status"] = "success"
        parsed["model_used"] = "gemini-flash-latest"
        return parsed
    except Exception as e:
        logger.error(f"Gemini analyze_telemetry error: {e}")
        # Try fallback model if primary failed
        try:
            response = client.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=prompt
            )
            text = response.text.strip()
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()
            parsed = json.loads(text)
            parsed["status"] = "success"
            parsed["model_used"] = "gemini-flash-lite-latest"
            return parsed
        except Exception as fallback_err:
            logger.error(f"Gemini fallback model error: {fallback_err}")
            return _fallback_analysis(log_entry, str(e))


def generate_evidentiary_report(log_entry: Dict[str, Any], link_info: Optional[Dict[str, Any]] = None) -> str:
    """
    Generates a formal, courtroom-ready Law Enforcement Evidentiary Dossier in Markdown format.
    """
    client = _get_genai_client()
    if not client:
        return f"# LAW ENFORCEMENT EVIDENTIARY DOSSIER\n\n**Error**: Gemini API Key is missing. Please configure GEMINI_API_KEY in `.env`."

    cleaned_log = {k: v for k, v in log_entry.items() if v is not None and v != ""}
    case_label = link_info.get("label", "N/A") if link_info else "N/A"
    case_id = link_info.get("case_id", "N/A") if link_info else "N/A"

    prompt = f"""
You are a senior Digital Forensics Examiner producing a formal, court-admissible Forensic Intelligence Report for law enforcement.

CASE INFORMATION:
- Case ID: {case_id}
- Case Label / Target: {case_label}
- Captured Log ID: {log_entry.get('id', 'N/A')}
- Timestamp (UTC): {log_entry.get('clicked_at') or log_entry.get('created_at', 'N/A')}

RAW TELEMETRY DATA:
{json.dumps(cleaned_log, indent=2, default=str)}

Generate a detailed, professional Markdown report structured as follows:

# LAW ENFORCEMENT DIGITAL FORENSICS EVIDENTIARY DOSSIER
**CLASSIFICATION**: CONFIDENTIAL // AUTHORIZED LAW ENFORCEMENT USE ONLY
**DATE GENERATED**: UTC System Timestamp

## 1. EXECUTIVE FORENSIC SUMMARY
(High-level overview of the captured event, suspect device, IP node, and true geographic position)

## 2. SUSPECT GEOLOCATION ANALYSIS
- **Resolved IP Address**: ...
- **ISP / Carrier**: ...
- **Autonomous System (ASN)**: ...
- **IP Coordinates**: ...
- **Hardware GPS Coordinates**: ... (Highlight accuracy radius and compare IP vs GPS)
- **Physical Address Estimate**: ...

## 3. DEVICE & HARDWARE FINGERPRINTING
- **Brand & Model**: ...
- **Operating System & Version**: ...
- **Browser & User-Agent**: ...
- **GPU Renderer (WebGL)**: ...
- **Screen & Display Parameters**: ...
- **Battery & Power Telemetry**: ...
- **Canvas / Audio Fingerprint Hashes**: ...

## 4. NETWORK & ANTI-FORENSIC ASSESSMENT
- **Proxy / VPN / Hosting Detection**: ...
- **Timezone Mismatch Verification**: ...
- **Incognito / AdBlocker Status**: ...

## 5. CAPTURED TARGET CREDENTIALS & SENSOR INTERCEPTS
(Summarize any captured photo URL, phone, name, email, pincode, or orientation if present)

## 6. INVESTIGATIVE RECOMMENDATIONS & LEGAL STEPS
(Actionable steps for subpoenas, search warrants, or court orders)

Make the tone objective, precise, and professional.
"""

    try:
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=prompt
        )
        return response.text
    except Exception as e:
        logger.error(f"Error generating evidentiary report: {e}")
        return f"# LAW ENFORCEMENT EVIDENTIARY DOSSIER\n\n**Error generating AI report**: {e}"


def generate_isp_subpoena(log_entry: Dict[str, Any]) -> str:
    """
    Drafts an official 18 U.S.C. § 2703(f) / Section 91 Preservation Request & Legal Subpoena Draft.
    """
    client = _get_genai_client()
    if not client:
        return "Error: Gemini API key is missing."

    ip = log_entry.get("ip_address") or log_entry.get("ip", "Unknown")
    isp = log_entry.get("isp", "Unknown ISP")
    org = log_entry.get("org", "Unknown Org")
    timestamp = log_entry.get("clicked_at") or log_entry.get("created_at", "N/A")

    prompt = f"""
You are a legal technician for a law enforcement agency.
Draft an official **IP Address Subscriber Information Preservation Request & Subpoena Notice** (under 18 U.S.C. § 2703(f) / Section 91 or equivalent local cybersecurity act) addressed to the Internet Service Provider.

DETAILS:
- ISP / Service Provider: {isp} / {org}
- Target IP Address: {ip}
- Exact Timestamp (UTC): {timestamp}
- User Agent: {log_entry.get('user_agent', 'N/A')}
- Geographic Node: {log_entry.get('city', '')}, {log_entry.get('country', '')}

Include formal legal sections:
1. FORMAL NOTICE OF PRESERVATION (Requesting 90-day preservation of subscriber logs, DHCP logs, billing info, MAC address, connection logs).
2. SPECIFIC TARGET CONNECTIONS & TIMESTAMPS
3. LEGAL AUTHORITY & PENALTIES FOR DESTRUCTION OF EVIDENCE
4. SUBPOENA INFORMATION REQUEST DRAFT (Full Name, Street Address, Billing Records, Associated IP History).

Output formatted cleanly in Markdown.
"""

    try:
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=prompt
        )
        return response.text
    except Exception as e:
        logger.error(f"Error generating subpoena draft: {e}")
        return f"Error drafting subpoena: {e}"


def chat_copilot(query: str, logs_context: List[Dict[str, Any]], conversation_history: Optional[List[Dict[str, str]]] = None) -> str:
    """
    Interactive Cyber Copilot AI chat assistant.
    Answers investigator questions based on collected tracking logs.
    """
    client = _get_genai_client()
    if not client:
        return "Gemini AI Copilot is currently offline. Please configure `GEMINI_API_KEY` in `.env`."

    # Limit context size to recent logs
    sample_logs = logs_context[:15]
    compact_logs = []
    for log in sample_logs:
        compact_logs.append({
            "id": log.get("id"),
            "clicked_at": log.get("clicked_at") or log.get("created_at"),
            "ip_address": log.get("ip_address") or log.get("ip"),
            "city": log.get("city"),
            "country": log.get("country"),
            "isp": log.get("isp"),
            "os": log.get("os"),
            "device_model": log.get("device_model"),
            "gps_lat": log.get("gps_lat"),
            "gps_lng": log.get("gps_lng"),
            "is_mobile": log.get("is_mobile"),
            "captured_name": log.get("captured_name"),
            "captured_phone": log.get("captured_phone")
        })

    system_context = f"""
You are "CyberTrack Copilot", an AI investigative assistant embedded in the CyberTrack dashboard.
You help law enforcement and cybersecurity analysts make sense of tracking logs, IP history, and target telemetry.

CURRENT CASE LOGS SUMMARY ({len(logs_context)} total logs recorded):
{json.dumps(compact_logs, indent=2, default=str)}

Answer the user's question concisely, accurately, and highlighting key evidence or patterns.
"""

    messages = [system_context]
    if conversation_history:
        for msg in conversation_history:
            messages.append(f"{msg.get('role', 'user').upper()}: {msg.get('content', '')}")
    messages.append(f"USER QUESTION: {query}")

    full_prompt = "\n\n".join(messages)

    try:
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=full_prompt
        )
        return response.text
    except Exception as e:
        logger.error(f"Error in chat_copilot: {e}")
        return f"Sorry, I encountered an issue analyzing the logs: {e}"


def generate_bait_preview(case_title: str, decoy_category: str) -> Dict[str, Any]:
    """
    Generates realistic decoy titles, headlines, and lure metadata using Gemini AI.
    """
    client = _get_genai_client()
    if not client:
        return {
            "title": f"Notice for {case_title}",
            "headline": "Important Document Verification Required",
            "suggested_slug_prefix": "doc-view",
            "decoy_text": "Please confirm your credentials to view this shared legal document."
        }

    prompt = f"""
Generate decoy lure content for a law enforcement tracking link.
Case context: {case_title}
Decoy category: {decoy_category} (e.g. Courier Delivery, Document Security, Banking Notice, News Article, System Verification)

Output JSON only with keys:
- "title": Decoy page HTML title
- "headline": Main header text on tracking page
- "suggested_slug_prefix": Short URL prefix (e.g., track-pkg, doc-sec)
- "decoy_text": Subtext / instructions shown to target on tracking page
"""

    try:
        response = client.models.generate_content(
            model="gemini-flash-latest",
            contents=prompt
        )
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return json.loads(text.strip())
    except Exception as e:
        logger.error(f"Error in generate_bait_preview: {e}")
        return {
            "title": f"Notice: {case_title}",
            "headline": "Document Verification Required",
            "suggested_slug_prefix": "notice",
            "decoy_text": "Please allow location access to verify your access permission."
        }


def _fallback_analysis(log_entry: Dict[str, Any], error_msg: str) -> Dict[str, Any]:
    """Fallback local rule-based analysis if Gemini API is unavailable."""
    anomalies = []
    risk_score = 10
    
    if log_entry.get("is_incognito"):
        anomalies.append("Target is browsing in Incognito/Private Mode")
        risk_score += 25
    if log_entry.get("has_ad_blocker"):
        anomalies.append("AdBlocker detected on target device")
        risk_score += 15
    ip_lat = log_entry.get("ip_lat") if log_entry.get("ip_lat") is not None else log_entry.get("lat")
    ip_lng = log_entry.get("ip_lng") if log_entry.get("ip_lng") is not None else log_entry.get("lon")
    if log_entry.get("gps_lat") and ip_lat is not None and ip_lng is not None:
        # Simple coordinate discrepancy check
        lat_diff = abs(log_entry.get("gps_lat", 0) - ip_lat)
        lng_diff = abs(log_entry.get("gps_lng", 0) - ip_lng)
        if lat_diff > 0.5 or lng_diff > 0.5:
            anomalies.append("Significant discrepancy between IP Geolocation and exact GPS hardware position (Possible VPN/Proxy)")
            risk_score += 35

    threat_level = (
        "CRITICAL" if risk_score >= 70 else
        "HIGH" if risk_score >= 50 else
        "MEDIUM" if risk_score >= 30 else
        "LOW"
    )

    return {
        "status": "fallback",
        "threat_level": threat_level,
        "risk_score": min(risk_score, 100),
        "summary": f"Local rule-based scan completed. ({error_msg})",
        "anomalies": anomalies or ["No obvious heuristic anomalies detected."],
        "device_fingerprint_insights": [
            f"Device: {log_entry.get('device_brand', 'Generic')} {log_entry.get('device_model', '')}",
            f"OS: {log_entry.get('os', 'Unknown')} | Browser: {log_entry.get('browser', 'Unknown')}"
        ],
        "location_verdict": "GPS data present" if log_entry.get("gps_lat") else "IP Geolocation only",
        "recommendations": [
            "Enable Gemini API Key for deep LLM forensic reasoning.",
            "Cross-reference IP address with local ISP records."
        ]
    }
