"""ai-creator-workflow: local-first workflow manager for AI content creators."""

from .core import (
    ARTIFACT_KINDS,
    CHECKLIST_ITEMS,
    STAGES,
    WorkflowError,
    Workspace,
    slugify,
)

__version__ = "0.1.0"

__all__ = [
    "ARTIFACT_KINDS",
    "CHECKLIST_ITEMS",
    "STAGES",
    "WorkflowError",
    "Workspace",
    "slugify",
    "__version__",
]
