"""Rebuild every paper figure. Usage: .venv/bin/python -I scripts/figures/make_all.py"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for name in ("fig1_mechanism", "fig2_diagnosis", "fig3_overview", "fig4_main_results", "fig5_analysis"):
    print(f"== {name}")
    runpy.run_path(str(HERE / f"{name}.py"), run_name="__main__")
