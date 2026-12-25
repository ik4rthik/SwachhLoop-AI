"""
SwachhLoop SI — Status Timeline Component
==========================================
The stages of one report, top to bottom.
"""

from frontend.components.badges import STATUS_MAP
from frontend.components.cards import card


def render_timeline(steps: list[dict]) -> None:
    """Each step is {"step": status name, "done": bool, "time": str or None}."""
    items = []
    for i, step in enumerate(steps):
        # The last stage reached is the current one, until the report is resolved
        now = step["done"] and i + 1 < len(steps) and not steps[i + 1]["done"]
        label = STATUS_MAP.get(step["step"], ("", step["step"].replace("_", " ").capitalize()))[1]
        time = f'<span>{step["time"]}</span>' if step.get("time") else ""
        items.append(f'<li class="{"now" if now else "done" if step["done"] else ""}">{label}{time}</li>')
    card(f'<ol class="line">{"".join(items)}</ol>', "Progress")
