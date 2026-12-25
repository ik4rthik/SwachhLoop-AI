# SwachhLoop SI — UI/UX Design System

> **Phase:** 2 — Unified Frontend Prototype  
> **Last updated:** September 2026

---

## Overview

One look for the whole website: a Keralam backwater at dusk in burgundy, with glass panels over it. The public pages (landing, sign-in) show the scene fully. The signed-in pages darken it, so white headings stay readable, and put everything people read or fill in on light glass.

Rules:

- White text on the scene, dark text on light glass. Nothing to read sits directly on a bright part of the picture.
- One filled burgundy button per panel: the step to take next.
- Icons only in the menu. No emojis anywhere.
- Colour carries meaning only for status: green is done, amber is under way, red is late or critical. The words always say it too.
- Every page fits a phone (from 360 px) and a laptop without sideways scrolling.

---

## Colours

| Name | Value | Use |
|------|-------|-----|
| Wine | `#6B2737` | Buttons, links, active items, logo |
| Ink | `#2B0A14` | Text on light glass |
| Soft | `#6A424D` | Secondary text on light glass |
| Good | `#2C6447` | Resolved, completed, active |
| Warn | `#8A4708` | Assigned, cleaning, high priority |
| Bad | `#AE1E1E` | Overdue, escalated, critical |

The font is Inter, with the system font for Malayalam.

---

## Where Things Are

| File | What it does |
|------|--------------|
| `frontend/components/design_system.py` | `BASE_CSS` for every page, `APP_CSS` for the signed-in pages, and `html()` |
| `frontend/components/public_design.py` | Styles of the landing and sign-in pages |
| `frontend/components/layout.py` | The menu: a glass rail on laptops, a bar at the bottom below 1000 px |
| `frontend/components/cards.py` | `page_header`, `section`, `card`, `facts`, `stats`, `table`, `complaint_card`, `task_card`, `profile` |
| `frontend/components/badges.py` | Status and priority labels |
| `frontend/components/timeline.py` | Progress of one report |
| `frontend/components/map_widget.py` | Schematic map (positions are real, streets are not drawn) |
| `frontend/components/follow_up.py` | Deadline, higher authorities, citizen's checks |
| `frontend/components/live.py`, `device/index.html` | Live camera photo, optional photo from the device, current location |
| `frontend/components/logo.py`, `scripts/draw_logo.py` | The logo |

Pages in `frontend/pages/` are built from these blocks and contain no colours of their own. Widgets that belong together go in `st.container(key="panel_…")`, which `APP_CSS` turns into a glass panel.

---

## Menu per Role

| Role | Pages |
|------|-------|
| Citizen | Home, Report waste, My reports, Nearby, Awareness, Notifications, Profile |
| Cleaner | Home, My tasks, Map, History, Notifications, Profile |
| Municipal staff | Home, Complaints, Waste map, Tasks, Escalations, Analytics, Notifications, Profile |
| Admin | Home, Users, Escalations, Notifications, SI monitoring, Knowledge base, Audit log, Settings |

On phones, notifications and logging out are at the top right.

---

## Mock Data Strategy

All prototype data lives in `frontend/data/mock_data.py`.

| Data | Description |
|------|-------------|
| `DEMO_USERS` | 4 demo accounts (Citizen, Cleaner, Staff, Admin) |
| `MOCK_COMPLAINTS` | 5 realistic complaints with full timeline data |
| `MOCK_TASKS` | 4 tasks for the Cleaner demo |
| `MOCK_NOTIFICATIONS` | Per-role notification lists |
| `MOCK_MAP_MARKERS` | Lat/lon markers for the prototype map |
| `MOCK_AWARENESS_CONTENT` | 5 awareness articles (English + Malayalam) |
| `MOCK_USERS_ADMIN` | 8 users for admin user management |
| `MOCK_SYSTEM_HEALTH` | Service health indicators |
| `MUNICIPAL_STATS` | KPI numbers for the municipal dashboard |
| `MOCK_AUDIT_LOG` | 8 audit log entries |

---

## Data

Pages get all data from `frontend/services/api_client.py`, which calls the backend (`API_BASE_URL`) with the signed-in person's token and escapes everything people wrote. The sample data above is used only when demo mode is switched on, and every page then says so.

The map is schematic: it places reports by their real GPS position but draws no streets. A street map (for example with Folium and OpenStreetMap) would replace the body of `render_map()`.

---

## Running the Application

```bash
# Terminal 1 — Backend (Phase 1 endpoints)
uvicorn backend.main:app --reload --port 8000

# Terminal 2 — Frontend
streamlit run frontend/app.py
```

**Demo Accounts** (local only, when `SEED_DEMO_USERS=true`):

| Role | Email | Password |
|------|-------|----------|
| Citizen | citizen@swachhloop.ai | demo123 |
| Cleaner | cleaner@swachhloop.ai | demo123 |
| Municipal Staff | staff@swachhloop.ai | demo123 |
| Admin | admin@swachhloop.ai | demo123 |
