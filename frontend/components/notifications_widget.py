"""
SwachhLoop SI — Notifications Page
===================================
The same list for every role.
"""

from frontend.components.cards import card, empty, page_header, section

TONES = {"success": "good", "warning": "bad", "error": "bad"}


def render_notifications(notifications: list[dict], role: str = "") -> None:
    """Unread notifications first, then the earlier ones."""
    page_header("Notifications")
    if not notifications:
        empty("No notifications yet.")
        return
    for title, read in (("New", False), ("Earlier", True)):
        items = [n for n in notifications if n.get("read", True) is read]
        if items:
            section(title)
        dot = "" if read else '<i class="unread"></i>'
        for item in items:
            card(
                f'<div class="row-t">{dot}{item["title"]}</div><p>{item["message"]}</p><div class="note">{item.get("time", "")}</div>',
                tone=TONES.get(item.get("type", ""), ""),
            )
