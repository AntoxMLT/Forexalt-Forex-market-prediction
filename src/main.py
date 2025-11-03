# === src/main.py ===
import sys
import subprocess
from pathlib import Path

def start_app():
    """Lance Streamlit sur src/interface/app.py"""
    app_path = Path(__file__).parent / "interface" / "app.py"
    cmd = [sys.executable, "-m", "streamlit", "run", str(app_path)]
    raise SystemExit(subprocess.call(cmd))

if __name__ == "__main__":
    start_app()
