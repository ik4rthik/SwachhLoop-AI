"""
SwachhLoop SI — Design System
==============================
BASE_CSS is used on every page. APP_CSS is the look of the signed-in pages: the
same dusk scene as the public pages (public_design.py), darkened so that white
headings stay readable, with light glass panels for everything people read or
fill in. See docs/ui-ux.md.
"""

import streamlit as st

BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
*, *::before, *::after { box-sizing: border-box; }
html, body, [data-testid="stAppViewContainer"] { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
footer, #MainMenu, [data-testid="stDecoration"] { display: none !important; }
</style>
"""

# Streamlit puts each st.container(key="x") in an element with class "st-key-x".
APP_CSS = """
<style>
[data-testid="stAppViewContainer"], .stApp { background: #2E0915 !important; }
[data-testid="stAppViewContainer"] {
  --wine: #6B2737; --ink: #2B0A14; --soft: #6A424D; --line: rgba(107,39,55,.15);
  --good: #2C6447; --warn: #8A4708; --bad: #AE1E1E;
  --panel: linear-gradient(160deg, rgba(255,253,252,.95), rgba(255,246,244,.88));
}
[data-testid="stAppViewContainer"]::before {
  content: ""; position: absolute; inset: 0; pointer-events: none;
  background: linear-gradient(180deg, rgba(46,9,21,.3), rgba(46,9,21,.56) 45%, rgba(46,9,21,.6)), url(app/static/backwater.webp) 74% 50% / cover;
}
[data-testid="stHeader"], [data-testid="stElementContainer"]:is(:has(style), :has(iframe[height="0"]:not(.stCustomComponentV1))) { display: none; }
[data-testid="stMain"] { position: relative; z-index: 1; color: #fff; }
[data-testid="stMain"] .block-container { max-width: 1480px !important; margin: 0 auto; padding: 8px 34px 56px 296px !important; }
[data-testid="stMain"] :is(p, div, button, input, textarea, label, a, b, li, td, th, dt, dd) { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] { margin: 0; color: inherit; }
[data-testid="stMain"] [data-testid="stCaptionContainer"], [data-testid="stMain"] [data-testid="stImageCaption"] { color: #F3DAD8 !important; font-size: 14px; }
[data-testid="stMain"] [data-testid="stImage"] img { border-radius: 20px; }

/* Headings on the scene */
.page-head { display: flex; flex-wrap: wrap; align-items: end; justify-content: space-between; gap: 8px 24px; margin-bottom: 10px; }
.page-h { font-size: clamp(29px, 3vw, 40px); font-weight: 650; letter-spacing: -.035em; line-height: 1.1; text-wrap: balance; }
.page-sub { margin-top: 7px; font-size: 16px; line-height: 1.5; color: #F6DDDB; }
.sec-h { margin: 14px 0 0; font-size: 20px; font-weight: 650; letter-spacing: -.02em; }

/* Light glass: anything to read or fill in */
.card, [class*="st-key-panel_"], [class*="st-key-row_"], .stExpander details {
  border: 1px solid rgba(255,255,255,.6); border-radius: 24px; background: var(--panel); color: var(--ink);
  box-shadow: 0 18px 44px -26px rgba(20,2,8,.7), inset 0 1px 0 #fff;
}
.card { padding: 22px 24px; font-size: 15px; line-height: 1.55; overflow-wrap: anywhere; }
[class*="st-key-panel_"] { padding: 24px; }
[class*="st-key-panel_"] > div, [class*="st-key-panel_"] :is(.stButton, .stTextInput, .stTextArea, .stSelectbox, .stFileUploader, .stMarkdown, .stForm, .stLinkButton) { width: 100% !important; }
.card-h { margin-bottom: 12px; font-size: 18px; font-weight: 650; letter-spacing: -.02em; }
.card p, .card li { font-size: 15px; line-height: 1.6; color: var(--soft); }
.card p { margin: 0; } .card p + p { margin-top: 8px; }
.card ul, .card ol { margin: 0; padding-left: 20px; } .card li { margin: 0 0 4px; }
.card a { color: var(--wine); font-weight: 650; }
.card.empty { padding: 40px 24px; text-align: center; color: var(--soft); }
.card.good .card-h { color: var(--good); } .card.bad .card-h { color: var(--bad); }
.card .row-t + p { margin-top: 3px; } .unread { display: inline-block; width: 9px; height: 9px; margin-right: 9px; border-radius: 50%; background: var(--wine); }
.card.good .unread { background: var(--good); } .card.bad .unread { background: var(--bad); }
.note { font-size: 14px; color: var(--soft); }

.facts { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 9px 20px; margin: 0; font-size: 15px; }
.facts :is(dt, dd) { margin: 0 !important; padding: 0; line-height: 1.5; } .facts dt { color: var(--soft); font-weight: 400; } .facts dd { font-weight: 550; }
.card > p + .facts { margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--line); }

/* Numbers: one strip, not a wall of boxes */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(118px, 1fr)); padding: 20px 6px; }
.stats > div { padding: 2px 20px; border-left: 1px solid var(--line); }
.stats > div:first-child { border-left: 0; }
.stats b { display: block; font-size: 36px; font-weight: 400; letter-spacing: -.045em; line-height: 1.1; font-variant-numeric: tabular-nums; }
.stats span { font-size: 14px; color: var(--soft); }
.stats .good b { color: var(--good); } .stats .warn b { color: var(--warn); } .stats .bad b { color: var(--bad); }

/* One report or task: its text and its button in one panel */
[class*="st-key-row_"] { flex-direction: row !important; align-items: center; gap: 18px !important; padding: 16px 18px 16px 22px; }
[class*="st-key-row_"] > div { width: auto !important; flex: none; }
[class*="st-key-row_"] > div:first-child { flex: 1 1 0; min-width: 0; }
[class*="st-key-row_"] :is(.stMarkdown, .stButton) { width: 100% !important; }
.row-t { font-size: 16px; font-weight: 600; letter-spacing: -.01em; line-height: 1.35; overflow-wrap: anywhere; }
.row-m { margin-top: 3px; font-size: 14px; line-height: 1.5; color: var(--soft); overflow-wrap: anywhere; }
.row-b, .badges { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 9px; }

.badge { display: inline-flex; align-items: center; gap: 6px; padding: 3px 11px; border-radius: 99px; font-size: 13px; font-weight: 600; line-height: 1.5; white-space: nowrap; background: rgba(107,39,55,.1); color: var(--wine); }
.badge.good { background: rgba(44,100,71,.13); color: var(--good); }
.badge.warn { background: rgba(160,84,10,.13); color: var(--warn); }
.badge.bad { background: rgba(174,30,30,.11); color: var(--bad); }
.badge.dot { background: none; padding-left: 2px; } .badge.dot::before { content: ""; width: 9px; height: 9px; border-radius: 50%; background: currentColor; }

/* Lists of records; on phones each record becomes a small block */
.stMarkdown .grid { width: 100%; border-collapse: collapse; margin: 0; } .stMarkdown .grid :is(thead, tr) { border: 0; }
.stMarkdown .grid :is(th, td) { padding: 11px 14px 11px 0; border: 0; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; font-size: 14px; line-height: 1.45; color: var(--ink); }
.stMarkdown .grid th { padding-top: 0; font-weight: 550; color: var(--soft); }
.stMarkdown .grid tr:last-child td { padding-bottom: 0; border-bottom: 0; }
.grid td:first-child { font-weight: 600; }

/* Progress of one report, in the order it happens */
.line { margin: 0 !important; padding: 0 !important; list-style: none; }
.line li { position: relative; margin: 0 !important; padding: 0 0 20px 30px; font-size: 15px; font-weight: 550; color: var(--soft); }
.line li:last-child { padding-bottom: 0; }
.line li::before { content: ""; position: absolute; left: 6px; top: 6px; bottom: -6px; width: 3px; background: rgba(107,39,55,.16); }
.line li:last-child::before { display: none; }
.line li::after { content: ""; position: absolute; left: 0; top: 4px; width: 15px; height: 15px; border-radius: 50%; background: #fff; border: 3px solid rgba(107,39,55,.28); }
.line .done, .line .now { color: var(--ink); }
.line .done::before { background: var(--wine); }
.line .done::after { background: var(--wine); border-color: var(--wine); }
.line .now::after { border-color: var(--wine); box-shadow: 0 0 0 5px rgba(107,39,55,.16); }
.line span { display: block; font-size: 14px; font-weight: 400; color: var(--soft); }

.contacts { margin: 14px 0 16px !important; padding: 0 !important; list-style: none; }
.contacts li { display: grid; gap: 1px; margin: 0 !important; padding: 11px 0; border-top: 1px solid var(--line); font-size: 15px; }
.contacts li:last-child { border-bottom: 1px solid var(--line); }
.contacts a { font-size: 17px; font-weight: 650; color: var(--wine) !important; text-decoration: none; } .contacts a:hover { text-decoration: underline; }
.contacts b { font-weight: 550; } .contacts span { font-size: 14px; color: var(--soft); }

.bars { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 14px 16px; font-size: 15px; }
.bars i { height: 10px; border-radius: 9px; background: rgba(107,39,55,.1); } .bars i b { display: block; height: 100%; border-radius: 9px; background: var(--wine); }
.bars strong { min-width: 2ch; text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; }
.st-key-after_report { flex-direction: row !important; flex-wrap: wrap; } .st-key-after_report > div, .st-key-after_report .stButton { width: auto !important; }

.map { padding: 8px; } .map svg { display: block; width: 100%; height: auto; border-radius: 17px; background: #F4E6E3; }
.legend { display: flex; flex-wrap: wrap; gap: 4px 16px; padding: 10px 10px 4px; font-size: 14px; color: var(--soft); }
.legend i { display: inline-block; width: 10px; height: 10px; margin-right: 6px; border-radius: 50%; }
.avatar { display: grid; place-items: center; flex: none; width: 40px; height: 40px; border-radius: 50%; background: var(--wine); color: #fff; font-size: 14px; font-weight: 650; }
.who { display: flex; align-items: center; gap: 16px; } .who .avatar { width: 62px; height: 62px; font-size: 21px; }

/* Buttons: white on the scene, burgundy on glass */
[data-testid="stMain"] :is(.stButton, .stFormSubmitButton) button, [data-testid="stMain"] .stLinkButton > a {
  min-height: 44px; padding: 0 22px; border-radius: 99px; border: 1px solid rgba(255,255,255,.42); background: rgba(255,255,255,.12); color: #fff;
  transition: background-color .2s, color .2s;
}
[data-testid="stMain"] :is(.stButton, .stFormSubmitButton) button p, [data-testid="stMain"] .stLinkButton > a p { font-size: 15px; font-weight: 600; letter-spacing: -.01em; }
[data-testid="stMain"] .stButton button:hover { background: rgba(255,255,255,.24); color: #fff; border-color: #fff; }
[data-testid="stMain"] .stButton button[kind="primary"] { background: #fff; border-color: #fff; color: var(--wine); }
[data-testid="stMain"] .stButton button[kind="primary"]:hover { background: #FFE9E6; color: var(--wine); }
[data-testid="stMain"] :is([class*="st-key-panel_"], [class*="st-key-row_"]) :is(.stButton, .stLinkButton) :is(button, a) { background: transparent; border-color: rgba(107,39,55,.4); color: var(--wine); }
[data-testid="stMain"] :is([class*="st-key-panel_"], [class*="st-key-row_"]) :is(.stButton, .stLinkButton) :is(button, a):hover { background: rgba(107,39,55,.09); color: var(--wine); border-color: var(--wine); }
[data-testid="stMain"] :is([class*="st-key-panel_"], [class*="st-key-row_"]) :is(.stButton, .stFormSubmitButton) button[kind^="primary"] { background: var(--wine); border-color: var(--wine); color: #fff; }
[data-testid="stMain"] :is([class*="st-key-panel_"], [class*="st-key-row_"]) :is(.stButton, .stFormSubmitButton) button[kind^="primary"]:hover { background: #81324A; color: #fff; }
[data-testid="stMain"] :is(button, a, summary):focus-visible { outline: 3px solid #E58E93 !important; outline-offset: 2px; box-shadow: none !important; }

/* Fields */
[data-testid="stMain"] :is([class*="st-key-panel_"], .stExpander) [data-testid="stWidgetLabel"] p { font-size: 15px; font-weight: 550; color: var(--ink); }
[data-testid="stMain"] [data-testid="stWidgetLabel"] p { color: #fff; }
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"], [data-baseweb="select"] > div) { border-radius: 15px; border: 1px solid rgba(107,39,55,.24); background: rgba(255,255,255,.94); color: var(--ink); overflow: hidden; }
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-baseweb="select"] > div) { min-height: 48px; align-items: center; }
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"]) * { background: transparent; border: 0; }
[data-testid="stMain"] :is(input, textarea) { font-size: 16px !important; color: var(--ink); }
[data-testid="stMain"] :is(input, textarea)::placeholder { color: #8A6670; opacity: 1; }
[data-testid="stMain"] :is([data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"], [data-baseweb="select"] > div):focus-within { border-color: var(--wine); box-shadow: 0 0 0 4px rgba(107,39,55,.16); }
[data-testid="stMain"] [data-testid="stFileUploaderDropzone"] { border-radius: 18px; border: 1.5px dashed rgba(107,39,55,.34); background: rgba(255,255,255,.7); color: var(--ink); }
[data-testid="stMain"] [data-testid="stFileUploaderDropzone"] button { min-height: 42px; white-space: nowrap; border-radius: 99px; border-color: rgba(107,39,55,.4); color: var(--wine); background: #fff; }
.st-key-filter { width: min(300px, 100%) !important; } .st-key-filter > div, .st-key-filter .stSelectbox { width: 100% !important; }

[data-testid="stMain"] .stAlert > div { border-radius: 18px; background: #FFF6F4; color: var(--ink); border: 1px solid rgba(255,255,255,.7); }
[data-testid="stMain"] .stAlert * { color: var(--ink); }
[data-testid="stMain"] .stExpander details summary { padding: 15px 20px; color: var(--ink); } [data-testid="stMain"] .stExpander summary p { font-size: 16px; font-weight: 600; }
[data-testid="stMain"] .stExpander details summary:hover { color: var(--wine); }
[data-testid="stMain"] .stExpander [data-testid="stExpanderDetails"] { padding: 4px 22px 20px; color: var(--soft); }
[class*="st-key-panel_"] .stExpander details { border: 1px solid rgba(107,39,55,.2); border-radius: 18px; background: rgba(255,255,255,.5); box-shadow: none; }
[data-testid="stMain"] [class*="st-key-panel_"] .stExpander summary p { font-size: 15px; font-weight: 550; }
[class*="st-key-panel_"] iframe { display: block; width: calc(100% + 8px) !important; margin: -4px; }
[data-testid="stMain"] .stForm { padding: 0; border: 0; }
[data-testid="stMain"] .stExpander .stFormSubmitButton > button { background: var(--wine); border-color: var(--wine); color: #fff; }
[data-testid="stMain"] .stCode pre { border-radius: 14px; background: rgba(107,39,55,.07); } [data-testid="stMain"] .stCode code { color: var(--ink); white-space: pre-wrap; }
[data-testid="stMain"] .stTabs [data-baseweb="tab-list"] { gap: 4px; padding: 4px; width: fit-content; max-width: 100%; border-radius: 99px; background: rgba(38,7,17,.5); }
[data-testid="stMain"] .stTabs [data-baseweb="tab"] { height: 42px; padding: 0 18px; border-radius: 99px; background: transparent; color: #fff; }
[data-testid="stMain"] .stTabs [data-baseweb="tab"] p { font-size: 15px; font-weight: 600; }
[data-testid="stMain"] .stTabs [aria-selected="true"] { background: #fff; color: var(--wine); }
[data-testid="stMain"] .stTabs :is([data-baseweb="tab-highlight"], [data-baseweb="tab-border"]) { display: none; }

/* Menu: a rail at the side on laptops, a bar at the bottom on tablets and phones */
.st-key-rail {
  position: fixed; z-index: 40; top: 18px; bottom: 18px; left: 18px; width: 246px !important; gap: 4px !important; padding: 20px 14px 14px; overflow-y: auto;
  border-radius: 28px; border: 1px solid rgba(255,255,255,.2); background: linear-gradient(170deg, rgba(92,30,47,.66), rgba(34,6,15,.72));
  -webkit-backdrop-filter: blur(24px) saturate(1.4); backdrop-filter: blur(24px) saturate(1.4); box-shadow: inset 0 1px 0 rgba(255,255,255,.24), 0 30px 70px -28px rgba(20,2,8,.8);
}
.st-key-rail > div, .st-key-rail :is(.stButton, .stMarkdown) { width: 100% !important; }
.brand { display: flex; align-items: center; gap: 10px; padding: 0 8px; font-size: 18px; font-weight: 650; letter-spacing: -.02em; white-space: nowrap; }
.brand .logo { width: 32px; height: 32px; }
.me { display: flex; align-items: center; gap: 11px; margin: 16px 0 12px; padding: 14px 8px; border-block: 1px solid rgba(255,255,255,.16); font-size: 15px; font-weight: 600; line-height: 1.35; overflow-wrap: anywhere; }
.me .avatar { background: #fff; color: var(--wine); } .me span { display: block; font-size: 14px; font-weight: 400; color: #F3DAD8; }
[data-testid="stMain"] .st-key-rail .stButton button { width: 100%; justify-content: flex-start; padding: 0 14px; border: 0; background: transparent; color: #fff; }
[data-testid="stMain"] .st-key-rail .stButton button:hover { background: rgba(255,255,255,.14); }
[data-testid="stMain"] .st-key-rail .stButton button[kind="primary"] { background: #fff; color: var(--wine); }
.st-key-rail [data-testid="stIconMaterial"] { font-size: 21px; margin-right: 6px; }
.st-key-sidebar_logout { margin-top: auto; }
.st-key-phone_bar { display: none !important; }

@media (max-width: 1000px) {
  [data-testid="stMain"] .block-container { padding: 14px 16px 118px !important; }
  .st-key-phone_bar {
    display: flex !important; flex-direction: row !important; align-items: center; gap: 2px !important; margin: -16px 0 8px; padding: 6px 6px 6px 8px; width: 100% !important;
    border-radius: 99px; border: 1px solid rgba(255,255,255,.24); background: rgba(74,19,35,.62); box-shadow: inset 0 1px 0 rgba(255,255,255,.24);
  }
  .st-key-phone_bar > div { width: auto !important; flex: none; } .st-key-phone_bar > div:first-child { flex: 1; min-width: 0; }
  .st-key-phone_bar :is(.stButton, .stMarkdown) { width: auto !important; }
  [data-testid="stMain"] .st-key-phone_bar .stButton button { min-width: 44px; padding: 0 10px; border: 0; background: transparent; }
  .st-key-rail {
    top: auto; bottom: max(10px, env(safe-area-inset-bottom)); left: 50%; transform: translateX(-50%); width: min(680px, calc(100% - 20px)) !important;
    flex-direction: row !important; gap: 2px !important; padding: 6px; overflow: auto hidden; scrollbar-width: none; background: linear-gradient(170deg, rgba(92,30,47,.94), rgba(34,6,15,.96));
  }
  .st-key-rail::-webkit-scrollbar { display: none; }
  .st-key-rail > div { width: auto !important; flex: 1 0 auto; } .st-key-rail > div:first-child, .st-key-rail > :is(.st-key-sidebar_logout, .st-key-nav_notifications) { display: none; }
  [data-testid="stMain"] .st-key-rail .stButton button { min-height: 58px; padding: 6px 4px; border-radius: 22px; flex-direction: column; justify-content: center; gap: 2px; }
  [data-testid="stMain"] .st-key-rail .stButton button p { width: min-content; margin: 0 auto; font-size: 11px; line-height: 1.15; letter-spacing: 0; text-align: center; overflow-wrap: normal; word-break: normal; }
  .st-key-rail [data-testid="stIconMaterial"] { margin: 0; font-size: 23px; }
}
@media (max-width: 640px) {
  .card, [class*="st-key-panel_"] { padding: 18px; border-radius: 22px; }
  [class*="st-key-row_"] { flex-direction: column !important; align-items: stretch; gap: 12px !important; padding: 16px 18px; }
  [class*="st-key-row_"] > div, [class*="st-key-row_"] > div:first-child { flex: none; width: 100% !important; }
  [class*="st-key-row_"] .stButton button { width: 100%; }
  .stats { grid-template-columns: repeat(2, 1fr); gap: 16px 0; padding: 18px 4px; }
  .stats > div { padding: 0 16px; } .stats > div:nth-child(odd) { border-left: 0; }
  .grid thead { display: none; } .grid tr { display: block; padding: 12px 0; } .stMarkdown .grid tr + tr { border-top: 1px solid var(--line); }
  .stMarkdown .grid td { display: inline-block; padding: 0 14px 2px 0; border: 0; color: var(--soft); } .stMarkdown .grid td:first-child { display: block; font-size: 15px; color: var(--ink); }
  [data-testid="stMain"] .stTabs [data-baseweb="tab"] { padding: 0 13px; }
}
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) { .st-key-rail { background: #3C0F1C; } }
@media (prefers-reduced-motion: reduce) { [data-testid="stMain"] * { transition: none !important; } }
</style>
"""


def html(markup: str) -> None:
    """Send markup on one line, so Markdown never treats indented lines as code."""
    st.markdown(" ".join(line.strip() for line in markup.splitlines()).strip(), unsafe_allow_html=True)


def inject_css() -> None:
    """Styles every page needs."""
    html(BASE_CSS)


def inject_app_css() -> None:
    """Styles of the signed-in pages."""
    html(APP_CSS)
