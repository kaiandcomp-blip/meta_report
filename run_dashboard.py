#!/usr/bin/env python3
"""Streamlit 대시보드를 실행합니다."""

import subprocess
import sys
import os

if __name__ == "__main__":
    root = os.path.dirname(os.path.abspath(__file__))
    app_path = os.path.join(root, "src", "dashboard", "app.py")
    subprocess.run([sys.executable, "-m", "streamlit", "run", app_path, "--server.port=8501"])
