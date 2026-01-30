"""Data models for conversion settings and results."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ConversionOptions:
    """User-selected conversion options."""

    input_pmx: Path
    output_vrm: Path
    use_external_tool: bool
    external_tool_path: Path | None


@dataclass(frozen=True)
class ConversionResult:
    """Result for a conversion attempt."""

    success: bool
    message: str
    output_path: Path | None = None
    log_path: Path | None = None
