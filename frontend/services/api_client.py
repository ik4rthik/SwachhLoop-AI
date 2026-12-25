"""
SwachhLoop SI — Frontend API Client
=====================================
All data fetching for the frontend goes through this module.

Failures are never hidden:
  - A page that cannot load its data shows the reason and stops.
  - A save that fails returns {"success": False, "message": <reason>}.
  - Sample data appears only with DEMO_MODE=true, which also shows a banner
    and refuses to save anything.

Text written by users is HTML-escaped by the _normalize_* functions, because
the pages place it inside HTML.
"""

import html
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
# 127.0.0.1, because Windows can need two seconds per request to look up "localhost".
API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
# Free hosting can take about a minute to wake the backend up.
_TIMEOUT = httpx.Timeout(75.0, connect=10.0)


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


DEMO_MODE = _env_flag("DEMO_MODE")
_DEMO_NOT_SAVED = "This is a demo with sample data, so nothing was saved."

# ---------------------------------------------------------------------------
# Sample data (used only when DEMO_MODE=true)
# ---------------------------------------------------------------------------
from frontend.data.mock_data import (
    DEMO_USERS,
    MOCK_COMPLAINTS,
    MOCK_TASKS,
    MOCK_NOTIFICATIONS,
    MOCK_MAP_MARKERS,
    MOCK_AWARENESS_CONTENT,
    MOCK_USERS_ADMIN,
    MOCK_SYSTEM_HEALTH,
    MUNICIPAL_STATS,
    MOCK_AUDIT_LOG,
)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

class ApiError(Exception):
    """A request failed. The message is safe to show to the user."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def _error_message(response: httpx.Response) -> str:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if response.status_code == 503 and detail:
        return str(detail)
    if response.status_code in (502, 503, 504):
        return "The server is starting up or unavailable. Please try again in a minute."
    if response.status_code >= 500 or not detail:
        return f"The server could not complete the request (error {response.status_code})."
    if isinstance(detail, list):  # FastAPI validation errors
        return "; ".join(
            f"{str(item.get('loc', ['field'])[-1]).replace('_', ' ')}: {item.get('msg', 'invalid')}"
            for item in detail
        )
    return str(detail)


def _request(method: str, path: str, **kwargs: Any) -> Any:
    """Call the backend and return its JSON, or raise ApiError."""
    token = st.session_state.get("access_token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        response = httpx.request(
            method, f"{API_BASE_URL}{path}", headers=headers, timeout=_TIMEOUT, **kwargs
        )
    except httpx.TimeoutException as err:
        logger.warning("%s %s timed out", method, path)
        raise ApiError("The server took too long to answer. Please try again.") from err
    except httpx.HTTPError as err:
        logger.warning("%s %s failed: %s", method, path, type(err).__name__)
        raise ApiError("Cannot reach the SwachhLoop server. Please try again shortly.") from err

    if response.status_code == 401 and token:
        _end_session()
    if response.is_error:
        logger.warning("%s %s returned %s", method, path, response.status_code)
        raise ApiError(_error_message(response), response.status_code)
    try:
        return response.json()
    except ValueError as err:
        raise ApiError("The server sent an unexpected answer.") from err


def _end_session() -> None:
    """Sign out and return to the login page."""
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["current_page_root"] = "login"
    st.session_state["login_notice"] = "Your session has expired. Please sign in again."
    st.rerun()


def _load(path: str, params: dict | None = None) -> Any:
    """Fetch data a page cannot be shown without; on failure say why and stop."""
    try:
        return _request("GET", path, params=params)
    except ApiError as err:
        st.error(f"Could not load this page. {err}")
        st.button("Try again", key="retry_load")
        st.stop()


def _load_one(path: str) -> dict | None:
    """Fetch a single record. None means it does not exist or is not yours."""
    try:
        return _request("GET", path)
    except ApiError as err:
        if err.status_code in (403, 404):
            return None
        st.error(f"Could not load this page. {err}")
        st.button("Try again", key="retry_load")
        st.stop()


def _save(method: str, path: str, **kwargs: Any) -> dict:
    """Send a change. The result always says whether the server accepted it."""
    if DEMO_MODE:
        return {"success": False, "message": _DEMO_NOT_SAVED}
    try:
        return {"success": True, "message": "", "data": _request(method, path, **kwargs)}
    except ApiError as err:
        return {"success": False, "message": str(err)}


def _safe(value: Any, default: str = "—") -> str:
    """Escape user text for use inside the pages' HTML."""
    if value is None or value == "":
        return default
    return html.escape(str(value)).replace("\r", "").replace("\n", "<br>")


@st.cache_data(ttl=600, max_entries=100, show_spinner=False)
def _fetch_photo(url: str) -> bytes:
    response = httpx.get(url, timeout=_TIMEOUT)
    response.raise_for_status()
    return response.content


def show_photo(image_url: str | None, caption: str, missing: str = "No photo was provided.") -> None:
    """Display a stored photo, or say plainly why there is none."""
    if not image_url:
        st.caption(f"{caption}: {missing}")
        return
    try:
        st.image(_fetch_photo(f"{API_BASE_URL}{image_url}"), caption=caption, use_container_width=True)
    except httpx.HTTPError:
        st.warning(f"{caption}: the photo could not be loaded.")


def show_extra_photo(image_url: str | None) -> None:
    """A photo added from the device. Named so nobody takes it for the camera photo."""
    if image_url:
        show_photo(image_url, "Added from the person's device")


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def authenticate_user(email: str, password: str) -> dict:
    """
    Sign in. Returns {"success", "message", "user"}; on success the token is
    kept in st.session_state["access_token"].
    """
    if DEMO_MODE:
        for user in DEMO_USERS:
            if user["email"].lower() == email.lower() and user["password"] == password:
                return {"success": True, "message": "", "user": user}
        return {"success": False, "message": "Invalid email or password."}

    result = _save("POST", "/api/auth/login", json={"email": email, "password": password})
    if result["success"]:
        st.session_state["access_token"] = result["data"]["access_token"]
        result["user"] = _normalize_user(result["data"]["user"])
    return result


def register_citizen(full_name: str, email: str, password: str, phone: str | None, ward: str | None) -> dict:
    """Create a citizen account."""
    return _save("POST", "/api/auth/register", json={
        "full_name": full_name,
        "email": email,
        "password": password,
        "phone": phone or None,
        "ward": ward or None,
    })


def _normalize_user(api_user: dict) -> dict:
    """Convert the API user to the format the pages expect."""
    name = api_user.get("full_name", "")
    return {
        "id": str(api_user.get("id", "")),
        "name": _safe(name, ""),
        "email": _safe(api_user.get("email"), ""),
        "role": api_user.get("role", "citizen"),
        "avatar_initials": _safe(api_user.get("avatar_initials") or _make_initials(name)),
        "ward": _safe(api_user.get("ward")),
        "phone": _safe(api_user.get("phone")),
        "joined": _fmt_datetime(api_user.get("created_at")).split(",")[0],
        "employee_id": _safe(api_user.get("employee_id")),
        "department": _safe(api_user.get("department")),
    }

def _make_initials(name: str) -> str:
    parts = name.strip().split()
    return "".join(p[0].upper() for p in parts[:2]) if parts else "?"


def get_demo_users() -> list[dict]:
    """
    Accounts for the login page's quick-fill. Empty on a real deployment, so the
    login page never advertises working credentials to the public.
    """
    production = os.environ.get("APP_ENV", "").strip().lower() == "production"
    if not DEMO_MODE and (production or not _env_flag("SEED_DEMO_USERS")):
        return []
    password = os.environ.get("DEMO_USER_PASSWORD", "demo123")
    return [
        {
            "email": u["email"],
            "role": u["role"],
            "name": u["name"],
            "password": u["password"] if DEMO_MODE else password,
        }
        for u in DEMO_USERS
    ]


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------

def get_complaints(citizen_id: str | None = None) -> list[dict]:
    """Fetch complaints. The backend limits the list to what the user may see."""
    if DEMO_MODE:
        if citizen_id:
            return [c for c in MOCK_COMPLAINTS if c.get("citizen_id") == citizen_id]
        return MOCK_COMPLAINTS
    return [_normalize_complaint(c) for c in _load("/api/complaints")]


def get_complaints_needing_attention() -> list[dict]:
    """Open reports that are overdue, reopened, escalated or critical (staff/admin)."""
    if DEMO_MODE:
        return [
            c for c in MOCK_COMPLAINTS
            if c["status"] == "ESCALATED" or (c["priority"] == "CRITICAL" and c["status"] != "RESOLVED")
        ]
    return [_normalize_complaint(c) for c in _load("/api/complaints", {"needs_attention": True})]


def get_complaint_by_id(complaint_id: str) -> dict | None:
    if DEMO_MODE:
        return next((c for c in MOCK_COMPLAINTS if c["id"] == complaint_id), None)
    result = _load_one(f"/api/complaints/{complaint_id}")
    return _normalize_complaint(result) if result else None


def submit_complaint(
    *,
    description: str,
    location_label: str,
    waste_type: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    photo: Any,
    extra_photo: Any = None,
) -> dict:
    """
    Submit a waste report. `photo` is from the live camera, `extra_photo` was
    added from the device.

    Arguments are named after the API's form fields, so a misspelt field is an
    error here rather than being dropped without notice.
    """
    fields = {
        "description": description,
        "location_label": location_label,
        "waste_type": waste_type,
        "latitude": latitude,
        "longitude": longitude,
    }
    data = {name: str(value) for name, value in fields.items() if value not in (None, "")}
    result = _save("POST", "/api/complaints", data=data, files=_photo_parts(photo, extra_photo))
    if result["success"]:
        result["complaint_id"] = str(result["data"]["id"])
        result["status"] = result["data"]["status"]
        result["extra_photo_saved"] = bool(result["data"]["extra_image_url"])
    return result


def _photo_parts(photo: Any, extra_photo: Any = None) -> dict | None:
    chosen = {"image": photo, "extra_image": extra_photo}
    return {
        field: (p.name, p.getvalue(), p.type or "image/jpeg") for field, p in chosen.items() if p is not None
    } or None


def _normalize_complaint(api_complaint: dict) -> dict:
    """Convert an API complaint to the format the pages expect."""
    citizen = api_complaint.get("citizen") or {}
    status = api_complaint["status"]
    confidence = api_complaint.get("waste_confidence")
    completed_at = api_complaint.get("completed_at")
    lat, lon = api_complaint.get("latitude"), api_complaint.get("longitude")
    location = api_complaint.get("location_label") or (f"{lat:.5f}, {lon:.5f}" if lat is not None else None)
    return {
        "id": str(api_complaint["id"]),
        "citizen_id": str(api_complaint["citizen_id"]),
        "citizen_name": _safe(citizen.get("full_name")),
        "title": _safe(api_complaint.get("title"), "Untitled Complaint"),
        "description": _safe(api_complaint.get("description")),
        "waste_type": _safe(api_complaint.get("waste_type"), "Not identified"),
        "location": _safe(location),
        "lat": lat,
        "lon": lon,
        "priority": api_complaint["priority"],
        "status": status,
        "reported_at": _fmt_datetime(api_complaint.get("reported_at")),
        "image_url": api_complaint.get("image_url"),
        "extra_image_url": api_complaint.get("extra_image_url"),
        "after_image_url": api_complaint.get("after_image_url"),
        "after_extra_image_url": api_complaint.get("after_extra_image_url"),
        "ai_confidence": round(confidence * 100) if confidence is not None else None,
        "ai_reason": (
            "Waste type identified from the photo."
            if confidence is not None
            else "Suggested from the reporter's own words. The photo has not been examined automatically."
        ),
        "assigned_cleaner": _safe(api_complaint.get("assigned_cleaner"), "") or None,
        "completed_at": _fmt_datetime(completed_at),
        "due_at": _fmt_datetime(api_complaint["due_at"]) if api_complaint.get("due_at") else None,
        "is_overdue": api_complaint.get("is_overdue", False),
        "escalated": bool(api_complaint.get("escalated_at")),
        "missed_deadlines": api_complaint.get("missed_deadlines", 0),
        "reopened_count": api_complaint.get("reopened_count", 0),
        "confirmed": bool(api_complaint.get("citizen_confirmed_at")),
        "can_recheck": api_complaint.get("can_recheck", False),
        "recheck_until": _fmt_datetime(api_complaint.get("recheck_until")),
        "rechecks": [
            {
                "still_there": r["still_there"],
                "note": _safe(r.get("note"), ""),
                "time": _fmt_datetime(r.get("created_at")),
                "image_url": r.get("image_url"),
                "extra_image_url": r.get("extra_image_url"),
                "after_image_url": r.get("after_image_url"),
            }
            for r in reversed(api_complaint.get("rechecks", []))
        ],
        "higher_authorities": api_complaint.get("higher_authorities", []),
        "next_statuses": api_complaint.get("next_statuses", []),
        "can_assign": api_complaint.get("can_assign", False),
        "timeline": _build_timeline(status),
    }


def recheck_complaint(complaint_id: str, still_there: bool, note: str = "", photo: Any = None, extra_photo: Any = None) -> dict:
    """The citizen's answer after an approved cleanup."""
    data = {"still_there": str(still_there).lower()}
    if note.strip():
        data["note"] = note.strip()
    return _save("POST", f"/api/complaints/{complaint_id}/recheck", data=data, files=_photo_parts(photo, extra_photo))


def assign_complaint(complaint_id: str, cleaner_id: int) -> dict:
    """Assign a complaint to a cleaner (creates the cleaning task)."""
    return _save("PATCH", f"/api/complaints/{complaint_id}/assign", json={"cleaner_id": cleaner_id})


def update_complaint_status(complaint_id: str, new_status: str) -> dict:
    """Change a complaint's status (staff/admin)."""
    return _save("PATCH", f"/api/complaints/{complaint_id}/status", json={"status": new_status})


def get_cleaners() -> list[dict]:
    """Active cleaners. Names are plain text, for use in a dropdown."""
    if DEMO_MODE:
        return [{"id": 2, "name": "Rajan Pillai"}]
    return [{"id": c["id"], "name": c["full_name"]} for c in _load("/api/tasks/cleaners")]


def create_admin_user(user_data: dict) -> dict:
    """Admin creates an account for any role."""
    return _save("POST", "/api/admin/users", json=user_data)


# India has one time zone and no daylight saving
KERALA_TIME = timezone(timedelta(hours=5, minutes=30))


def _fmt_datetime(value: str | None) -> str:
    if not value:
        return "—"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is None:  # SQLite returns UTC without saying so
            moment = moment.replace(tzinfo=timezone.utc)
        moment = moment.astimezone(KERALA_TIME)
        return f"{moment.day} {moment:%b %Y}, {moment.hour % 12 or 12}:{moment:%M %p}"
    except ValueError:
        return html.escape(value[:16])


_STATUS_ORDER = ["SUBMITTED", "VALIDATED", "ASSIGNED", "CLEANING", "VERIFICATION", "RESOLVED"]


def _build_timeline(current_status: str) -> list[dict]:
    if current_status == "ESCALATED":
        return [{"step": s, "done": True, "time": None} for s in ("SUBMITTED", "ESCALATED")]
    reached = _STATUS_ORDER.index(current_status)
    return [
        {"step": s, "done": i <= reached, "time": None}
        for i, s in enumerate(_STATUS_ORDER)
    ]


# ---------------------------------------------------------------------------
# Tasks (Cleaner)
# ---------------------------------------------------------------------------

def get_tasks(cleaner_id: str | None = None) -> list[dict]:
    if DEMO_MODE:
        return MOCK_TASKS
    return [_normalize_task(t) for t in _load("/api/tasks")]


def get_task_by_id(task_id: str) -> dict | None:
    if DEMO_MODE:
        return next((t for t in MOCK_TASKS if t["id"] == task_id), None)
    result = _load_one(f"/api/tasks/{task_id}")
    return _normalize_task(result) if result else None


def start_task(task_id: str) -> dict:
    return _save("PATCH", f"/api/tasks/{task_id}", json={"status": "IN_PROGRESS"})


def finish_task(task_id: str, photo: Any, extra_photo: Any = None) -> dict:
    """Send the after-photo, then complete the task. Safe to retry."""
    uploaded = _save("POST", f"/api/tasks/{task_id}/evidence", files=_photo_parts(photo, extra_photo))
    if not uploaded["success"]:
        return uploaded
    return _save("PATCH", f"/api/tasks/{task_id}", json={"status": "COMPLETED"})


def _normalize_task(api_task: dict) -> dict:
    lat, lon = api_task.get("complaint_latitude"), api_task.get("complaint_longitude")
    location = api_task.get("complaint_location") or (f"{lat:.5f}, {lon:.5f}" if lat is not None else None)
    return {
        "id": str(api_task["id"]),
        "complaint_id": str(api_task["complaint_id"]),
        "title": _safe(api_task.get("complaint_title"), f"Task #{api_task['id']}"),
        "waste_type": _safe(api_task.get("complaint_waste_type"), "Not identified"),
        "location": _safe(location),
        "lat": lat,
        "lon": lon,
        "priority": api_task.get("complaint_priority") or "MEDIUM",
        "distance": _safe(api_task.get("distance")),
        "estimated_time": _safe(api_task.get("estimated_time")),
        "reported_at": _fmt_datetime(api_task.get("created_at")),
        "assigned_at": _fmt_datetime(api_task.get("assigned_at")),
        "due_at": _fmt_datetime(api_task.get("complaint_due_at")),
        "status": api_task["status"],
        "description": _safe(api_task.get("complaint_description")),
        "image_url": api_task.get("before_image_url"),
        "extra_image_url": api_task.get("before_extra_image_url"),
        "after_image_url": api_task.get("after_image_url"),
        "after_extra_image_url": api_task.get("after_extra_image_url"),
    }


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

def get_notifications(role: str) -> list[dict]:
    """Notifications for the signed-in user."""
    if DEMO_MODE:
        return MOCK_NOTIFICATIONS.get(role, [])
    return [_normalize_notification(n) for n in _load("/api/notifications")]


def count_unread(role: str) -> int:
    """Unread count for the top bar, which must not block the page if it fails."""
    if DEMO_MODE:
        return sum(1 for n in MOCK_NOTIFICATIONS.get(role, []) if not n.get("read", True))
    try:
        return sum(1 for n in _request("GET", "/api/notifications") if not n["is_read"])
    except ApiError:
        return 0


def _normalize_notification(api_notif: dict) -> dict:
    return {
        "id": str(api_notif.get("id", "")),
        "type": api_notif.get("type", "info"),
        "title": _safe(api_notif.get("title"), ""),
        "message": _safe(api_notif.get("message"), ""),
        "time": _fmt_datetime(api_notif.get("created_at", "")),
        "read": api_notif.get("is_read", False),
    }


# ---------------------------------------------------------------------------
# Map Data
# ---------------------------------------------------------------------------

def get_map_markers(filter_type: str | None = None) -> list[dict]:
    if DEMO_MODE:
        if filter_type:
            return [m for m in MOCK_MAP_MARKERS if m["type"] == filter_type]
        return MOCK_MAP_MARKERS

    markers = [
        {
            "id": str(m.get("id", "")),
            "lat": m.get("lat"),
            "lon": m.get("lon"),
            "type": m.get("type", "MEDIUM"),
            "label": _safe(m.get("label"), ""),
            "complaint_id": str(m.get("complaint_id", "")),
        }
        for m in _load("/api/complaints/map-markers")
    ]
    if filter_type:
        markers = [m for m in markers if m["type"] == filter_type]
    return markers


# ---------------------------------------------------------------------------
# Awareness (static content)
# ---------------------------------------------------------------------------

def get_awareness_content(language: str = "en") -> list[dict]:
    return MOCK_AWARENESS_CONTENT


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

def get_all_users() -> list[dict]:
    if DEMO_MODE:
        return MOCK_USERS_ADMIN
    return [_normalize_admin_user(u) for u in _load("/api/admin/users")]


def _normalize_admin_user(api_user: dict) -> dict:
    role_display = {
        "citizen": "Citizen",
        "cleaner": "Cleaner",
        "municipal_staff": "Municipal Staff",
        "admin": "Admin",
    }
    return {
        "id": str(api_user.get("id", "")),
        "name": _safe(api_user.get("full_name"), ""),
        "email": _safe(api_user.get("email"), ""),
        "role": role_display.get(api_user.get("role", ""), api_user.get("role", "")),
        "ward": _safe(api_user.get("ward")),
        "status": "Active" if api_user.get("is_active", True) else "Inactive",
        "joined": _fmt_datetime(api_user.get("created_at", "")).split(",")[0],
    }


def get_system_health() -> list[dict]:
    if DEMO_MODE:
        return MOCK_SYSTEM_HEALTH
    return _load("/api/admin/health")


def get_municipal_stats() -> dict:
    if DEMO_MODE:
        return MUNICIPAL_STATS
    return _load("/api/stats/municipal")


def get_audit_log() -> list[dict]:
    if DEMO_MODE:
        return MOCK_AUDIT_LOG
    return [_normalize_audit(e) for e in _load("/api/admin/audit-log")]


def _normalize_audit(entry: dict) -> dict:
    actor = entry.get("actor_name") or "System"
    return {
        "time": _fmt_datetime(entry.get("created_at", "")),
        "user": _safe(actor),
        "action": _safe(entry.get("detail") or entry.get("action")),
        "type": entry.get("action", ""),
    }


# ---------------------------------------------------------------------------
# Backend Health Check (real — always calls actual backend)
# ---------------------------------------------------------------------------

def check_backend_health() -> dict:
    """Check if the backend API is reachable."""
    try:
        response = httpx.get(f"{API_BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            return {"online": True, "data": response.json()}
        return {"online": False, "error": f"HTTP {response.status_code}"}
    except Exception as exc:
        return {"online": False, "error": str(exc)}
