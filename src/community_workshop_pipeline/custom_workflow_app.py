from __future__ import annotations

from .config import WorkflowConfig
from .models import WorkflowResult
from .workflow import run_workflow


class CustomWorkflowApp:
    """Small deterministic application wrapper for the runnable workflow."""

    def __init__(self, config: WorkflowConfig | None = None):
        self.config = config or WorkflowConfig()
        if self.config.ai_role != "none":
            raise ValueError("This reference implementation only supports the deterministic 'none' AI role.")

    def run(self) -> WorkflowResult:
        return run_workflow(self.config)

