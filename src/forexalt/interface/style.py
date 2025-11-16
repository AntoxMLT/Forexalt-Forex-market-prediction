# src/forexalt/interface/style.py

from textwrap import dedent
from typing import List, Dict

import streamlit as st

PRIMARY = "#2A8C55"
BRAND = "FOREXALT"


def apply_global_style() -> None:
    """Configure the Streamlit page and inject the global CSS."""
    st.set_page_config(
        page_title="ForeXalt",
        page_icon="💹",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    st.markdown(
        dedent(
            f"""
<style>
/* Font + variables */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');
:root {{
  --fx-primary: {PRIMARY};
  --fx-primary-2: #0E5132;
  --fx-bg: #FAFFFD;
  --fx-ink: #0F172A;
  --fx-ink-sub: #334155;
  --fx-card: rgba(255,255,255,0.78);
  --fx-border: rgba(15, 23, 42, .08);
  --fx-ok: #16a34a;
  --fx-warn: #f59e0b;
  --fx-info: #2563eb;
}}

/* Hidden Streamlit header + unified background */
header[data-testid="stHeader"], div[data-testid="stToolbar"] {{ display:none !important; }}
html, body, [data-testid="stAppViewContainer"] {{ background: var(--fx-bg) !important; }}
.block-container {{ padding-top: 1.0rem !important; padding-bottom: 2.2rem !important; }}
* {{ font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif; }}

/* Status ribbon */
.fx-ribbon {{
  margin: .2rem 0 1rem 0;
  padding: .55rem .9rem;
  border-radius: 12px;
  background: linear-gradient(90deg, rgba(22,163,74,.10), rgba(22,163,74,.05));
  border: 1px solid rgba(22,163,74,.18);
  color: var(--fx-ink);
  display:flex; gap:.6rem; align-items:center;
}}
.fx-chip {{
  padding:.2rem .55rem; font-size:.78rem; font-weight:800; letter-spacing:.25px;
  border-radius:999px; border:1px solid rgba(0,0,0,.08);
  background:#fff; color:var(--fx-ink-sub);
}}
.fx-dot-ok {{ width:10px; height:10px; border-radius:999px; background:var(--fx-ok); box-shadow:0 0 0 4px rgba(22,163,74,.15); }}
.fx-dot-info {{ width:10px; height:10px; border-radius:999px; background:var(--fx-info); box-shadow:0 0 0 4px rgba(37,99,235,.12); }}

/* HERO (base) */
.fx-hero {{
  position: relative;
  padding: 22px 22px;
  border-radius: 18px;
  background: radial-gradient(1200px 380px at -10% 0%, rgba(42,140,85,.10) 0%, rgba(42,140,85,0) 55%),
              radial-gradient(1200px 380px at 110% 0%, rgba(37,99,235,.10) 0%, rgba(37,99,235,0) 55%),
              #ffffff;
  border: 1px solid var(--fx-border);
  box-shadow: 0 10px 20px rgba(0,0,0,.06);
}}


.fx-hero-core {{
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}

.fx-hero-title{{
  margin-top: 0.4rem;
  font-size: 2.1rem;
  font-weight: 900;
  letter-spacing: .25px;
  color: var(--fx-ink);
}}
.fx-hero-logo-wrapper {{
  margin-bottom: 0.4rem;
}}

.fx-logo {{
  max-width: 220px;
  height: auto;
  display: block;
}}



/* Centered hero layout with vertical side words */
.fx-hero-center {{
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}}

/* Row = left word + logo + right word */
.fx-hero-row {{
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 32px;
  margin-bottom: 10px;
}}

/* Big logo block */
.fx-hero-logo-block {{
  max-width: 900px;
  width: 100%;
  border-radius: 16px;
  overflow: hidden;
  background: #f5f5f5;
  box-shadow: 0 12px 24px rgba(0,0,0,.10);
}}

.fx-hero-logo-block img.fx-logo {{
  display: block;
  width: 100%;
  height: auto;
}}

/* Vertical side words */
.fx-hero-sideword {{
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: .35em;
  text-transform: uppercase;
  color: #f5fff9;

  writing-mode: vertical-rl;
  text-orientation: mixed;

  padding: 12px 6px;
  border-radius: 999px;

  background: radial-gradient(circle at 30% 30%, #78D6A4 0%, var(--fx-primary) 50%, var(--fx-primary-2) 100%);
  box-shadow: 0 8px 18px rgba(0,0,0,.25);
}}

.fx-side-left  {{ margin-right: 4px; }}
.fx-side-right {{ margin-left: 4px; }}

/* Subtitle + small keywords under the logo */
.fx-hero-subtitle {{
  margin-top: 0.6rem;
  font-size: 0.95rem;
  color: var(--fx-ink-sub);
  max-width: 640px;
}}

.fx-hero-keywords {{
  margin-top: 0.3rem;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  font-size: 0.8rem;
  color: var(--fx-ink-sub);
}}

.fx-hero-keywords span::before {{
  content: "• ";
  color: var(--fx-primary);
}}

.fx-hero-actions {{
  margin-top: 0.6rem;
}}

/* Mobile: hide vertical words */
@media (max-width: 900px) {{
  .fx-hero-row {{
    gap: 16px;
  }}
  .fx-hero-sideword {{
    display: none;
  }}
}}

.fx-hero h1 {{
  margin:0; font-size: 2.2rem; font-weight: 900; color: var(--fx-ink); letter-spacing:.3px;
  display:flex; align-items:center; gap:.6rem;
}}
.fx-hero p {{ margin:.4rem 0 0 0; color: var(--fx-ink-sub); font-weight:600; }}
.fx-hero .fx-uline {{
  height:3px; width:100%; border-radius:999px; margin-top:.55rem;
  background: linear-gradient(90deg, var(--fx-primary) 0%, #6CD9A4 50%, transparent 100%);
  mask: linear-gradient(90deg, #000 60%, transparent 100%);
  -webkit-mask: linear-gradient(90deg, #000 60%, transparent 100%);
  animation: fx-sheen 2.8s ease-in-out infinite;
}}
@keyframes fx-sheen {{
  0%   {{ opacity:.55; transform:translateX(-8%) }}
  50%  {{ opacity:1;   transform:translateX(0) }}
  100% {{ opacity:.55; transform:translateX(-8%) }}
}}

/* QUICK ACTIONS */
.fx-actions {{
  display:flex; gap:10px; flex-wrap:wrap; margin-top:.9rem;
}}
.fx-btn {{
  display:inline-flex; align-items:center; gap:.6rem;
  background: var(--fx-primary); color:#fff; border:1px solid var(--fx-primary);
  text-decoration:none; font-weight:800; padding:.65rem .9rem; border-radius:12px;
  box-shadow: 0 8px 16px rgba(42,140,85,.25); transition:transform .12s ease, filter .15s ease;
}}
.fx-btn:hover {{ transform: translateY(-1px); filter:brightness(1.03); }}
.fx-btn.sec {{
  background:#fff; color:var(--fx-ink); border:1px solid var(--fx-border);
  box-shadow: 0 6px 12px rgba(0,0,0,.06);
}}

/* STAT CARDS */
.fx-stats {{
  display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:14px; margin-top:14px;
}}
@media (max-width:1100px) {{
  .fx-stats {{ grid-template-columns:1fr; }}
}}
.fx-card {{
  background:#fff; border:1px solid var(--fx-border); border-radius:16px;
  padding:16px 18px; box-shadow:0 10px 18px rgba(0,0,0,.06);
}}
.fx-card h3 {{
  margin:0 0 .25rem 0; font-size:.92rem; color:var(--fx-ink-sub); font-weight:800;
}}
.fx-card .val {{
  font-size:1.6rem; font-weight:900; color:var(--fx-ink); letter-spacing:.3px;
}}
.fx-card .hint {{
  font-size:.85rem; color:var(--fx-ink-sub);
}}

/* WHAT’S NEW */
.fx-news {{
  margin-top:18px; display:grid; gap:10px;
}}
.fx-news-item {{
  background:#fff; border:1px solid var(--fx-border);
  border-radius:14px; padding:12px 14px; display:flex; gap:10px; align-items:center;
}}
.fx-badge {{
  font-size:.72rem; font-weight:900; padding:.15rem .5rem; border-radius:999px;
  border:1px solid rgba(0,0,0,.08); background:#F6FFF9; color:var(--fx-ink-sub);
}}

/* Glass-like expanders */
div.streamlit-expanderHeader {{
  background: rgba(255,255,255,.65) !important;
  border: 1px solid var(--fx-border) !important;
  border-radius: 14px !important;
  box-shadow: 0 10px 20px rgba(0,0,0,.05);
}}
details[open] > summary.streamlit-expanderHeader {{
  background: rgba(255,255,255,.82) !important;
}}
div.streamlit-expanderContent {{
  background: rgba(255,255,255,.65) !important;
  border: 1px solid var(--fx-border) !important; border-top:none !important;
  border-radius: 0 0 14px 14px !important; box-shadow: 0 10px 20px rgba(0,0,0,.05);
}}

/* Buttons (ripple + focus) */
.stButton > button {{
  position:relative; overflow:hidden;
  background: var(--fx-primary) !important; border: 1px solid var(--fx-primary) !important;
  color:#fff !important; font-weight:800 !important; border-radius:12px !important;
  padding:.7rem 1rem !important; letter-spacing:.2px; box-shadow:0 8px 16px rgba(42,140,85,.25);
}}
.stButton > button:after {{
  content:""; position:absolute; left:50%; top:50%; width:0; height:0; border-radius:100%;
  background: rgba(255,255,255,.35); transform:translate(-50%,-50%);
  transition: width .25s ease, height .25s ease, opacity .35s ease; opacity:0;
}}
.stButton > button:active:after {{
  width:220px; height:220px; opacity:1; transition:0s;
}}

/* Sliders */
[data-baseweb="slider"] > div {{ border-color: var(--fx-primary) !important; }}
[data-baseweb="slider"] div[role="slider"] {{ background: var(--fx-primary) !important; }}
[data-testid="stTickBar"] > div {{
  background: linear-gradient(90deg, var(--fx-primary) 0%, #6CD9A4 100%) !important;
}}

/* DataFrames */
div[data-testid="stVerticalBlock"] .stDataFrame,
.stDataFrame div[data-testid="stTable"] {{
  filter: drop-shadow(0 10px 18px rgba(0,0,0,.06));
}}
.stDataFrame [role="table"] thead th {{
  position: sticky; top: 0; z-index: 1; background: #f6fff9 !important;
  color: var(--fx-ink) !important; border-bottom: 1px solid var(--fx-border) !important;
}}
.stDataFrame tbody tr:nth-child(odd) td {{ background: #fbfffd; }}
.stDataFrame tbody tr:hover td {{ background: #f1fff7; }}

/* Plotly cards hover */
div[data-testid="stPlotlyChart"] > div {{
  background:#fff; border:1px solid var(--fx-border); border-radius:14px;
  transition: box-shadow .18s ease, transform .18s ease, border-color .18s ease;
}}
div[data-testid="stPlotlyChart"] > div:hover {{
  border-color: rgba(42,140,85,.28); box-shadow: 0 16px 28px rgba(42,140,85,.15);
  transform: translateY(-1px);
}}

/* Left rail (compact + tooltips) */
button[kind="header"]{{visibility:hidden;}}
.fx-rail {{
  position:fixed; z-index:9999; top:0; left:0; height:100vh; width:84px;
  background: linear-gradient(180deg,#0C1A14 0%,#0E2319 60%,#0F2C1E 100%);
  border-right:1px solid rgba(255,255,255,.06);
  padding:10px 8px 12px 8px; display:grid; gap:8px; align-content:start;
}}
.fx-brand{{text-align:center; color:#bfe9cf; font-weight:900; letter-spacing:.35px; font-size:11px;}}
.fx-bubbles{{ display:grid; gap:10px; margin-top:6px; }}
.fx-bubble {{
  position:relative; display:grid; place-items:center;
  width:48px; height:48px; margin:0 auto; border-radius:9999px; color:#fff; text-decoration:none; user-select:none;
  background: radial-gradient(circle at 30% 30%, #78D6A4 0%, var(--fx-primary) 50%, var(--fx-primary-2) 100%);
  box-shadow:0 8px 16px rgba(0,0,0,.30), inset 0 0 0 2px rgba(255,255,255,.10);
  transition: transform .13s ease, box-shadow .22s ease, filter .22s ease;
}}
.fx-bubble:hover {{ transform: translateX(6px) scale(1.02); filter:saturate(1.06); }}
.fx-bubble.active {{
  box-shadow:0 14px 24px rgba(16,48,166,.30), inset 0 0 0 2px rgba(255,255,255,.22);
  transform: translateX(2px);
}}
.fx-emoji{{ font-size:22px; line-height:1; filter:drop-shadow(0 4px 8px rgba(0,0,0,.35)); }}
.fx-label {{
  position:absolute; left:60px; top:50%; transform:translateY(-50%) translateX(-10px);
  opacity:0; pointer-events:none; white-space:nowrap; background:rgba(8,14,28,.96); color:#EAF2FF; font-weight:800;
  border:1px solid rgba(255,255,255,.12); border-radius:9999px; padding:6px 10px; font-size:12px; letter-spacing:.25px;
  box-shadow:0 10px 20px rgba(0,0,0,.35); transition: transform .18s ease, opacity .18s ease;
}}
.fx-bubble:hover .fx-label {{ opacity:1; transform:translateY(-50%) translateX(0); }}

/* Push main content to the right of the rail */
.block-container {{ margin-left: 100px; }}
@media (max-width:900px){{ .block-container {{ margin-left: 92px; }} }}
</style>
"""
        ),
        unsafe_allow_html=True,
    )


def _qp_get(name: str, default: str) -> str:
    """Helper to read a query parameter, compatible with older Streamlit APIs."""
    try:
        return st.query_params.get(name, default)
    except Exception:
        return st.experimental_get_query_params().get(name, [default])[0]


def render_left_rail(items: List[Dict], active: str) -> None:
    """Render the left navigation rail."""
    ok_flag = st.session_state.get("accepted_disclaimer") or _qp_get("ok", "")
    qs_ok = "&ok=1" if ok_flag else ""

    html = [
        '<div class="fx-rail">',
        f'<div class="fx-brand">{BRAND}</div>',
        '<div class="fx-bubbles">',
    ]

    for it in items:
        key = it["key"]
        href = it["href"]
        icon = it.get("emoji", "❖")
        label = it["label"]

        active_cls = " active" if key == active else ""
        href2 = f"{href}{qs_ok}"

        html.append(
            f'<a class="fx-bubble{active_cls}" href="{href2}" target="_self" rel="noopener">'
            f'<span class="fx-emoji">{icon}</span>'
            f'<span class="fx-label">{label}</span>'
            f"</a>"
        )

    html += ["</div>", "</div>"]

    st.markdown("\n".join(html), unsafe_allow_html=True)
