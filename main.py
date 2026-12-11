"""Entry point for the DELTA <-> WYE Converter & Electrical Engineering Suite."""

from __future__ import annotations

import matplotlib
matplotlib.use("TkAgg")

from ee_suite.ui.app import launch_app


if __name__ == "__main__":
    launch_app()
