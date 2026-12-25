"""
SwachhLoop SI — Design of the Public Pages
============================================
The look shared by the landing and sign-in pages: one dusk scene that stays in
place (drawn by scripts/draw_backdrop.py) with glass panels moving over it.

The scroll effects are plain CSS scroll-driven animations. Browsers without
them, and visitors who ask for reduced motion, get the finished page instead.
"""

import streamlit as st

from frontend.components.design_system import html
from frontend.components.logo import logo_html

# Streamlit puts each st.container(key="x") in an element with class "st-key-x".
_SHARED_CSS = """
<style>
[data-testid="stAppViewContainer"], .stApp { background: #2E0915 !important; }
[data-testid="stAppViewContainer"] {
  --wine: #6B2737; --ink: #2B0A14; --soft: #6A424D;
  --light: rgba(255,250,249,.74); --dark: rgba(38,7,17,.46);
  timeline-scope: --page;
}
[data-testid="stAppViewContainer"]::before, [data-testid="stAppViewContainer"]::after { content: ""; position: absolute; inset: 0; pointer-events: none; }
[data-testid="stAppViewContainer"]::before { background: url(app/static/backwater.webp) 74% 50% / cover; }
[data-testid="stAppViewContainer"]::after {
  background: url(app/static/palms-left.webp) left bottom / auto 84% no-repeat, url(app/static/palms-right.webp) right bottom / auto 84% no-repeat;
}
[data-testid="stHeader"] { display: none; }
[data-testid="stMain"] { position: relative; z-index: 1; scroll-timeline: --page block; scroll-behavior: smooth; }
[data-testid="stMain"] .block-container { padding: 0 !important; max-width: none !important; }
[data-testid="stMain"] [data-testid="stMarkdownContainer"] { margin: 0; }
[data-testid="stMain"], [data-testid="stMain"] :is(p, div, span, button, input, label, a, b, li) {
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
.pub-h { margin: 0; font-weight: 650; letter-spacing: -.035em; line-height: 1.05; text-wrap: balance; }

/* Glass: blurred backdrop, a bright upper edge and a soft shadow */
.glass, .st-key-pub_nav, .st-key-land_role_row, .st-key-login_card {
  border-radius: 30px; border: 1px solid rgba(255,255,255,.34);
  -webkit-backdrop-filter: blur(26px) saturate(1.5); backdrop-filter: blur(26px) saturate(1.5);
  box-shadow: 0 30px 70px -28px rgba(20,2,8,.62), inset 0 1px 0 rgba(255,255,255,.55), inset 0 0 0 .5px rgba(255,255,255,.2);
}
.glass.light, .st-key-login_card { background: linear-gradient(160deg, rgba(255,253,252,.9), rgba(255,246,244,.74)); color: var(--ink); }
.glass.dark, .st-key-land_role_row { background: linear-gradient(160deg, rgba(74,19,35,.44), rgba(34,6,15,.58)); border-color: rgba(255,255,255,.2); color: #fff; box-shadow: 0 30px 70px -28px rgba(20,2,8,.62), inset 0 1px 0 rgba(255,255,255,.26); }

/* Bar at the top */
.st-key-pub_nav {
  position: fixed; z-index: 50; top: 14px; left: 50%; transform: translateX(-50%);
  width: min(1120px, calc(100% - 28px)) !important; border-radius: 99px;
  flex-direction: row !important; align-items: center; justify-content: space-between; gap: 12px !important;
  padding: 7px 7px 7px 18px; background: linear-gradient(160deg, rgba(255,255,255,.26), rgba(255,255,255,.12)); color: #fff;
}
.st-key-pub_nav > div, .st-key-pub_nav .stMarkdown, .st-key-pub_nav .stButton { width: auto !important; }
.st-key-pub_nav > div:first-child { flex: 1; }
.bar { display: flex; align-items: center; justify-content: space-between; gap: 24px; }
.brand { display: flex; align-items: center; gap: 10px; font-size: 17px; font-weight: 650; letter-spacing: -.02em; white-space: nowrap; }
.brand .logo { width: 30px; height: 30px; }
.bar nav { display: flex; gap: 4px; margin-right: 8px; }
.bar nav a { padding: 11px 14px; border-radius: 99px; color: #fff !important; font-size: 15px; font-weight: 500; text-decoration: none !important; }
.bar nav a:hover { background: rgba(255,255,255,.16); }

/* Buttons */
[data-testid="stMain"] .stButton > button, [data-testid="stMain"] .stFormSubmitButton > button {
  min-height: 46px; padding: 0 24px !important; border-radius: 99px !important; border: 0 !important; white-space: nowrap;
  transition: transform .2s, background-color .2s, box-shadow .2s;
}
[data-testid="stMain"] .stButton > button p, [data-testid="stMain"] .stFormSubmitButton > button p { font-size: 16px; font-weight: 600; letter-spacing: -.01em; }
.st-key-pub_nav .stButton > button { background: #fff !important; color: var(--wine) !important; }
[data-testid="stMain"] button:focus-visible, .bar a:focus-visible, .foot a:focus-visible { outline: 3px solid #FFD3D0 !important; outline-offset: 3px; }

@media (max-width: 820px) {
  [data-testid="stAppViewContainer"]::before { background-position: 70% 50%; }
  [data-testid="stAppViewContainer"]::after { background-size: auto 56%; background-position: left -92px bottom, right -84px bottom; }
  .glass, .st-key-land_role_row, .st-key-login_card { border-radius: 26px; -webkit-backdrop-filter: blur(16px) saturate(1.4); backdrop-filter: blur(16px) saturate(1.4); }
  .st-key-pub_nav { padding-left: 14px; }
  .bar nav { display: none; }
}
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass.light, .st-key-login_card { background: #FBF1F0; }
  .glass.dark, .st-key-land_role_row, .st-key-pub_nav { background: #4A1323; }
}
</style>
"""

LANDING_CSS = """
<style>
[data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0; }

.st-key-land_hero { min-height: 100svh; align-items: center; justify-content: center; padding: 104px 20px 48px; width: 100% !important; }
.st-key-land_hero > div, .st-key-land_hero .stMarkdown, .st-key-land_hero .stButton { width: 100% !important; text-align: center; }
.hero .pub-h { color: #fff; font-size: clamp(42px, 6.6vw, 84px); text-shadow: 0 2px 40px rgba(34,6,15,.4); }
.hero p { margin: 20px auto 30px; max-width: 24em; text-wrap: balance; color: #FFECE8; font-size: clamp(17px, 1.5vw, 20px); line-height: 1.5; text-shadow: 0 1px 18px rgba(34,6,15,.6); }
.st-key-land_hero .stButton > button { min-height: 56px; padding: 0 36px !important; background: #fff !important; color: var(--wine) !important; box-shadow: 0 18px 44px -10px rgba(34,6,15,.6) !important; }
.st-key-land_hero .stButton > button p { font-size: 18px; }
.st-key-land_hero .stButton > button:hover { transform: translateY(-2px); }

/* One report, followed to the end */
.track { width: min(760px, 100%); margin: clamp(38px, 7vh, 76px) auto 0; padding: 24px 28px 22px; text-align: left; }
.track-top { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 24px; }
.track b { display: block; font-size: 19px; font-weight: 650; letter-spacing: -.02em; }
.track-top span { font-size: 15px; color: var(--soft); }
.track-top div:last-child { text-align: right; }
.stages { display: grid; grid-template-columns: repeat(4, 1fr); margin: 22px 0 0 !important; padding: 0 !important; list-style: none; }
.stages li { position: relative; margin: 0 !important; padding: 25px 0 0 !important; font-size: 15px; font-weight: 550; color: var(--soft); }
.stages li::before { content: ""; position: absolute; top: 5px; left: 0; right: 0; height: 4px; background: rgba(107,39,55,.16); }
.stages li:first-child::before { border-radius: 9px 0 0 9px; } .stages li:last-child::before { border-radius: 0 9px 9px 0; }
.stages li::after { content: ""; position: absolute; top: 0; left: 0; width: 14px; height: 14px; border-radius: 50%; background: #fff; border: 3px solid rgba(107,39,55,.28); }
.stages .done, .stages .now { color: var(--ink); }
.stages .done::before { background: var(--wine); }
.stages .done::after { background: var(--wine); border-color: var(--wine); }
.stages .now::after { border-color: var(--wine); box-shadow: 0 0 0 5px rgba(107,39,55,.16); }

/* Sections */
.band { width: min(1120px, calc(100% - 40px)); margin: 0 auto clamp(22px, 3vw, 36px); padding: clamp(30px, 5vw, 64px); scroll-margin-top: 92px; }
.band .pub-h { font-size: clamp(30px, 4vw, 50px); }
.steps { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: clamp(20px, 3vw, 40px); margin: clamp(28px, 4vw, 48px) 0 0 !important; padding: 0 !important; list-style: none; }
.steps li { margin: 0 !important; padding: 18px 0 0 !important; border-top: 1.5px solid rgba(107,39,55,.3); font-size: 16px; line-height: 1.5; text-wrap: pretty; color: var(--soft); }
.steps b { display: block; margin-bottom: 4px; font-size: 21px; font-weight: 650; letter-spacing: -.02em; color: var(--ink); }
.times { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: clamp(20px, 3vw, 44px); margin-top: clamp(28px, 4vw, 48px); }
.times b { display: block; font-size: clamp(40px, 5.4vw, 68px); font-weight: 300; letter-spacing: -.05em; line-height: 1; white-space: nowrap; }
.times span { display: block; margin-top: 12px; font-size: 16px; line-height: 1.5; color: #F6DDDB; }
.late { margin: clamp(28px, 4vw, 48px) 0 0 !important; padding-top: 24px; border-top: 1px solid rgba(255,255,255,.22); font-size: clamp(18px, 1.8vw, 22px) !important; line-height: 1.45; letter-spacing: -.01em; }

/* Roles */
.st-key-land_roles { width: 100% !important; align-items: center; padding: clamp(56px, 9vw, 110px) 20px clamp(64px, 10vw, 120px); }
.st-key-land_roles > div, .st-key-land_roles .stMarkdown { width: 100% !important; text-align: center; }
.roles-h { color: #fff; font-size: clamp(30px, 4vw, 50px); text-shadow: 0 2px 30px rgba(34,6,15,.6); }
.st-key-land_role_row { width: min(820px, 100%) !important; margin: 28px auto 0; padding: 10px; display: grid !important; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px !important; border-radius: 40px; }
.st-key-land_role_row > div, .st-key-land_role_row .stButton { width: 100% !important; }
.st-key-land_role_row .stButton > button { width: 100%; min-height: 58px; padding: 0 8px !important; background: rgba(255,255,255,.12) !important; color: #fff !important; }
.st-key-land_role_row .stButton > button:hover { background: #fff !important; color: var(--wine) !important; }

/* Footer */
.st-key-land_foot { width: 100% !important; padding: clamp(36px, 5vw, 60px) max(20px, calc(50% - 560px)) 22px; background: #FFF8F6; color: var(--ink); scroll-margin-top: 70px; }
.st-key-land_foot > div, .st-key-land_foot .stMarkdown { width: 100% !important; }
.foot { display: grid; grid-template-columns: 1.3fr .8fr 2fr; gap: 36px clamp(28px, 5vw, 72px); font-size: 15px; line-height: 1.5; }
.foot .brand { color: var(--wine); margin-bottom: 12px; }
.foot h3, .foot strong { display: block; margin: 0 0 10px; padding: 0; font-size: 15px; font-weight: 650; color: var(--ink); }
.foot p, .foot span { font-size: 15px; color: var(--soft); margin: 0; }
.foot a { color: var(--wine) !important; font-weight: 600; text-decoration: none; }
.foot a:hover { text-decoration: underline; }
.foot .links a { display: block; padding: 5px 0; }
.lines { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px 28px; }
.lines a, .lines span { display: block; }
.st-key-land_legal { flex-direction: row !important; align-items: center; justify-content: space-between; margin-top: 30px; padding-top: 12px; border-top: 1px solid rgba(107,39,55,.16); width: 100% !important; }
.st-key-land_legal > div, .st-key-land_legal .stMarkdown, .st-key-land_legal .stButton { width: auto !important; }
.st-key-land_legal p { font-size: 14px; color: var(--soft); }
.st-key-land_legal .stButton > button { padding: 0 4px !important; background: none !important; color: var(--wine) !important; box-shadow: none !important; }
.st-key-land_legal .stButton > button p { font-size: 15px; color: var(--wine); }

@media (max-width: 820px) {
  .st-key-land_hero { padding: 96px 20px 36px; }
  .track { padding: 20px 20px 18px; }
  .track-top div:last-child { text-align: left; }
  .stages li { font-size: 13px; }
  .steps, .times { grid-template-columns: minmax(0, 1fr); gap: 22px; }
  .times > div { display: grid; grid-template-columns: 138px minmax(0, 1fr); align-items: center; gap: 14px; }
  .times b { font-size: 32px; font-weight: 400; } .times span { margin: 0; }
  .st-key-land_role_row { grid-template-columns: repeat(2, minmax(0, 1fr)); border-radius: 38px; }
  .foot { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 420px) { .lines { grid-template-columns: minmax(0, 1fr); } }

@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    [data-testid="stAppViewContainer"]::before { animation: pub-near linear both; animation-timeline: --page; }
    [data-testid="stAppViewContainer"]::after { animation: pub-part linear both; animation-timeline: --page; animation-range: 0 140vh; transform-origin: 50% 100%; }
    .hero { animation: pub-lift linear both; animation-timeline: --page; animation-range: 0 70vh; }
    .rise { animation: pub-rise linear both; animation-timeline: view(); animation-range: entry 0% entry 55%; }
    .steps li { animation: pub-settle linear both; animation-timeline: view(); animation-range: entry 20% cover 32%; }
  }
}
@keyframes pub-near { to { transform: scale(1.08); } }
@keyframes pub-part { to { transform: scale(1.22) translateY(5%); opacity: .8; } }
@keyframes pub-lift { to { opacity: 0; transform: translateY(-40px); } }
@keyframes pub-rise { from { transform: translateY(46px); } to { transform: none; } }
@keyframes pub-settle { from { border-color: rgba(107,39,55,0); opacity: .35; } to { opacity: 1; } }
</style>
"""

LOGIN_CSS = """
<style>
[data-testid="stMain"] [data-testid="stVerticalBlock"] { gap: 0; }
[data-testid="stMain"] .st-key-login_card, .st-key-login_card [data-testid="stVerticalBlock"] { gap: 14px; }
.st-key-login_page { min-height: 100svh; align-items: center; justify-content: center; padding: 100px 20px 40px; width: 100% !important; }
.st-key-login_page > div { width: 100% !important; }
.st-key-login_card { width: min(460px, 100%) !important; margin: 0 auto; padding: clamp(24px, 5vw, 38px); }
.st-key-login_card > div, .st-key-login_card [data-testid="stForm"], .st-key-login_card .stTabs, .st-key-login_card :is(.stButton, .stMarkdown, .stAlert) { width: 100% !important; }
.login-h { font-size: 32px; color: var(--ink); }
.st-key-login_card [data-testid="stForm"] { padding: 0; border: 0; }
.st-key-login_card label p { font-size: 15px; font-weight: 550; color: var(--ink); }
.st-key-login_card [data-testid="stTextInputRootElement"] { height: 50px; border-radius: 15px; border: 1px solid rgba(107,39,55,.22); background: rgba(255,255,255,.8); overflow: hidden; }
.st-key-login_card [data-testid="stTextInputRootElement"]:focus-within { border-color: var(--wine); box-shadow: 0 0 0 4px rgba(107,39,55,.14); }
.st-key-login_card [data-testid="stTextInputRootElement"] * { background: transparent !important; border: 0 !important; box-shadow: none !important; }
.st-key-login_card input { height: 48px; font-size: 16px !important; color: var(--ink) !important; border: 0 !important; box-shadow: none !important; }
.st-key-login_card input::placeholder { color: #8A6670; opacity: 1; }
.st-key-login_card [data-testid="InputInstructions"] { display: none; }
.st-key-login_card .stFormSubmitButton > button { width: 100%; min-height: 52px; background: var(--wine) !important; color: #fff !important; }
.st-key-login_card .stFormSubmitButton > button p { color: #fff; }
.st-key-login_card .stFormSubmitButton > button:hover { background: #81324A !important; }
.st-key-login_card .stTabs [data-baseweb="tab-list"] { display: grid; grid-template-columns: 1fr 1fr; gap: 0; padding: 4px; border: 0; border-radius: 99px; background: rgba(107,39,55,.12); }
.st-key-login_card .stTabs [data-baseweb="tab"] { height: 42px; justify-content: center; border-radius: 99px; background: transparent; }
.st-key-login_card .stTabs [data-baseweb="tab"] p { font-size: 15px; font-weight: 600; color: var(--soft); }
.st-key-login_card .stTabs [aria-selected="true"] { background: #fff !important; box-shadow: 0 3px 10px rgba(58,12,26,.16); }
.st-key-login_card .stTabs [aria-selected="true"] p { color: var(--wine); }
.st-key-login_card .stTabs :is([data-baseweb="tab-highlight"], [data-baseweb="tab-border"]) { display: none; }
.st-key-login_card .stTabs [data-baseweb="tab-panel"] { padding-top: 20px; }
.st-key-login_card .stButton > button { width: 100%; background: none !important; color: var(--wine) !important; box-shadow: none !important; }
.st-key-login_card .stButton > button p { font-size: 15px; }
</style>
"""


def open_public_page(page_css: str, button: str, key: str, links: str = "") -> bool:
    """Styles, backdrop and the bar at the top. Returns True if its button was pressed."""
    html(_SHARED_CSS)
    html(page_css)
    with st.container(key="pub_nav"):
        html(f'<div class="bar"><div class="brand">{logo_html(on_dark=True)}SwachhLoop SI</div>{links}</div>')
        return st.button(button, key=key)
