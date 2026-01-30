"""Conversion pipeline for PMX to VRM."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from pmx2vrm_gui.internal_converter import convert_pmx_to_vrm
from pmx2vrm_gui.models import ConversionOptions, ConversionResult


logger = logging.getLogger(__name__)


class ConversionError(Exception):
    """Raised when conversion fails."""


class ConverterBackend:
    """Abstract backend interface."""

    def convert(self, options: ConversionOptions) -> ConversionResult:
        raise NotImplementedError


class ExternalToolBackend(ConverterBackend):
    """Converter backend using an external executable."""

    def __init__(self, executable: Path) -> None:
        self._executable = executable

    def convert(self, options: ConversionOptions) -> ConversionResult:
        if not self._executable.exists():
            return ConversionResult(
                success=False,
                message=(
                    "外部コンバータが見つかりません。" "パスを確認してください。"
                ),
            )

        command = [
            str(self._executable),
            "--input",
            str(options.input_pmx),
            "--output",
            str(options.output_vrm),
        ]
        logger.info("Running external converter: %s", " ".join(command))

        process = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        if process.returncode != 0:
            logger.error("External converter failed: %s", process.stderr)
            return ConversionResult(
                success=False,
                message=(
                    "外部コンバータが失敗しました。ログを確認してください。"
                ),
            )

        return ConversionResult(
            success=True,
            message="変換が完了しました。",
            output_path=options.output_vrm,
        )


class InternalBackend(ConverterBackend):
    """Internal converter backend."""

    def convert(self, options: ConversionOptions) -> ConversionResult:
        return convert_pmx_to_vrm(options.input_pmx, options.output_vrm)


class Converter:
    """Facade that selects conversion backend."""

    def __init__(self, options: ConversionOptions) -> None:
        self._options = options

    def run(self) -> ConversionResult:
        if self._options.use_external_tool and self._options.external_tool_path:
            backend: ConverterBackend = ExternalToolBackend(
                self._options.external_tool_path
            )
        else:
            backend = InternalBackend()
        return backend.convert(self._options)
