"""
SwachhLoop SI — Status & Priority Badges
==========================================
HTML for the small labels on reports and tasks.
"""

# status -> (tone, label); tones are styled in design_system.py
STATUS_MAP = {
    "SUBMITTED": ("", "Submitted"),
    "VALIDATED": ("", "Validated"),
    "ASSIGNED": ("warn", "Assigned"),
    "CLEANING": ("warn", "Cleaning"),
    "VERIFICATION": ("warn", "Being checked"),
    "RESOLVED": ("good", "Resolved"),
    "ESCALATED": ("bad", "Escalated"),
    "PENDING": ("", "Not started"),
    "IN_PROGRESS": ("warn", "In progress"),
    "CANCELLED": ("", "Cancelled"),
    "COMPLETED": ("good", "Completed"),
}

PRIORITY_MAP = {
    "CRITICAL": ("bad", "Critical"),
    "HIGH": ("warn", "High priority"),
    "MEDIUM": ("", "Medium priority"),
    "LOW": ("good", "Low priority"),
}


def status_badge_html(status: str) -> str:
    tone, label = STATUS_MAP.get(status.upper(), ("", status))
    return f'<span class="badge {tone}">{label}</span>'


def priority_badge_html(priority: str) -> str:
    tone, label = PRIORITY_MAP.get(priority.upper(), ("", priority))
    return f'<span class="badge dot {tone}">{label}</span>'
