from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ROOT_DIR = Path(__file__).resolve().parents[2]
FIXTURES_DIR = ROOT_DIR / "fixtures"
SITES_DIR = FIXTURES_DIR / "sites"
SNAPSHOTS_DIR = FIXTURES_DIR / "browser_snapshots"
ARTIFACTS_DIR = ROOT_DIR / "artifacts" / "latest"
TMP_DIR = ROOT_DIR / "tmp"
DEFAULT_TIMEZONE = "America/Chicago"


@dataclass(slots=True)
class WorkflowConfig:
    """Runtime settings for the deterministic reviewable workflow."""

    browser_mode: Literal["auto", "required", "snapshot"] = "auto"
    ai_role: Literal["none"] = "none"
    base_url: str | None = None
    output_dir: Path = ARTIFACTS_DIR
    report_path: Path = ARTIFACTS_DIR / "run_report.html"
    temp_dir: Path = TMP_DIR
    run_embedded_server: bool = True

    def ensure_directories(self) -> None:
        """Create the tracked artifact directories needed by the workflow."""

        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.report_path.parent.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
