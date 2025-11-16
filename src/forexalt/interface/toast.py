import base64
from pathlib import Path
from textwrap import dedent
from typing import Tuple, Any, Callable

import streamlit as st

def _file_to_b64(path: str) -> Tuple[str, str]:
    """
    Read a file and return its base64-encoded content and MIME type.

    Returns ("", "") if the file does not exist.
    """
    p = Path(path)
    if not p.exists():
        return "", ""
    b64 = base64.b64encode(p.read_bytes()).decode()

    lower = path.lower()
    if lower.endswith(".mp4"):
        return b64, "video/mp4"
    if lower.endswith(".webm"):
        return b64, "video/webm"
    if lower.endswith(".gif"):
        return b64, "image/gif"

    return b64, "application/octet-stream"


def show_toast_loader(
    message: str = "Loading…",
    video_path: str | None = "assets/forexalt_loader.mp4",
    where: str = "br",
):
    """
    Display a floating toast-like loader on the screen.

    Parameters
    ----------
    message:
        Text displayed next to the loader.
    video_path:
        Optional path to a local video (mp4/webm) or gif.
        If the file is missing, a default animated dot is used.
    where:
        Position key: "br" (bottom-right), "tr" (top-right), "tc" (top-center).

    Returns
    -------
    A Streamlit placeholder that can be cleared later (toast.empty()).
    """
    ph = st.empty()

    pos_css = {
        "br": "right:18px; bottom:18px;",
        "tr": "right:18px; top:18px;",
        "tc": "left:50%; transform:translateX(-50%); top:18px;",
    }.get(where, "right:18px; bottom:18px;")

    b64, mime = ("", "")
    if video_path:
        b64, mime = _file_to_b64(video_path)

    if b64 and mime.startswith("video/"):
        media = (
            f'<video autoplay muted loop playsinline '
            f'src="data:{mime};base64,{b64}"></video>'
        )
    elif b64 and mime == "image/gif":
        media = (
            f'<img class="fx-img" src="data:{mime};base64,{b64}" alt="loading" />'
        )
    else:
        media = '<div class="fx-dot"></div>'

    html = dedent(
        f"""
        <style>
          .fx-toast {{
            position: fixed; {pos_css} z-index: 99998;
            background: rgba(23, 32, 41, 0.92);
            border: 1px solid rgba(255,255,255,.10);
            backdrop-filter: blur(6px);
            color: #EAF2FF;
            padding: 14px 16px;
            width: 320px;
            border-radius: 14px;
            display: grid;
            grid-template-columns: 56px 1fr;
            gap: 12px;
            box-shadow: 0 14px 30px rgba(0,0,0,.28);
            animation: fx-in .18s ease-out forwards;
          }}
          .fx-toast video,
          .fx-toast .fx-img {{
            width:56px; height:56px; object-fit:contain;
          }}
          .fx-msg {{
            font-weight:700; letter-spacing:.2px; line-height:1.25;
          }}
          .fx-dot {{
            width:56px; height:56px; border-radius:9999px;
            background: radial-gradient(
              circle at 30% 30%,
              #78D6A4 0%, #2A8C55 45%, #115534 100%
            );
            animation: fx-pulse 1.05s ease-in-out infinite;
          }}
          @keyframes fx-pulse {{
            0%   {{ transform:scale(.92); opacity:.9; }}
            50%  {{ transform:scale(1.03); opacity:1; }}
            100% {{ transform:scale(.92); opacity:.9; }}
          }}
          @keyframes fx-in {{
            from {{ opacity:0; transform:translateY(8px); }}
            to   {{ opacity:1; transform:translateY(0); }}
          }}
        </style>
        <div class="fx-toast">{media}<div class="fx-msg">{message}</div></div>
        """
    )
    ph.markdown(html, unsafe_allow_html=True)
    return ph


def run_with_toast(
    fn: Callable[..., Any],
    *args,
    message: str = "Loading…",
    **kwargs,
):
    """
    Execute a function while showing the toast loader.

    Usage:
        result = run_with_toast(long_task, arg1, arg2, message="Updating database…")

    The toast is closed automatically once the function finishes
    (whether it succeeds or raises).
    """
    toast = show_toast_loader(message=message, where="br")
    try:
        return fn(*args, **kwargs)
    finally:
        toast.empty()
