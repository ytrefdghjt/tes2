"""GUI application for PMX to VRM conversion."""

from __future__ import annotations

import logging
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pmx2vrm_gui.converter import Converter
from pmx2vrm_gui.logging_config import configure_logging
from pmx2vrm_gui.models import ConversionOptions


APP_NAME = "PMX to VRM Converter"
DEFAULT_OUTPUT_SUFFIX = ".vrm"


class App(tk.Tk):
    """Main GUI application."""

    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("640x360")
        self.resizable(False, False)

        self._log_path = configure_logging(Path("logs"))
        self._logger = logging.getLogger(__name__)

        self._input_path = tk.StringVar()
        self._output_path = tk.StringVar()
        self._use_external_tool = tk.BooleanVar(value=True)
        self._external_tool_path = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=16)
        main.grid(row=0, column=0, sticky="nsew")

        ttk.Label(main, text="PMXファイル").grid(row=0, column=0, sticky="w")
        input_entry = ttk.Entry(main, textvariable=self._input_path, width=50)
        input_entry.grid(row=1, column=0, sticky="w")
        ttk.Button(
            main,
            text="参照",
            command=self._select_input,
        ).grid(row=1, column=1, padx=(8, 0))

        ttk.Label(main, text="出力VRMファイル").grid(row=2, column=0, sticky="w")
        output_entry = ttk.Entry(main, textvariable=self._output_path, width=50)
        output_entry.grid(row=3, column=0, sticky="w")
        ttk.Button(
            main,
            text="参照",
            command=self._select_output,
        ).grid(row=3, column=1, padx=(8, 0))

        external_frame = ttk.Labelframe(main, text="外部コンバータ")
        external_frame.grid(row=4, column=0, columnspan=2, pady=(16, 0), sticky="ew")

        ttk.Checkbutton(
            external_frame,
            text="外部ツールを使用する",
            variable=self._use_external_tool,
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            external_frame, text="チェックを外すと内部コンバータを使用します。"
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

        tool_entry = ttk.Entry(
            external_frame, textvariable=self._external_tool_path, width=48
        )
        tool_entry.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Button(
            external_frame,
            text="参照",
            command=self._select_external_tool,
        ).grid(row=1, column=1, padx=(8, 0), pady=(8, 0))

        ttk.Button(
            main,
            text="変換開始",
            command=self._run_conversion,
        ).grid(row=5, column=0, columnspan=2, pady=(24, 0))

        ttk.Label(
            main, text="ログファイル: " + str(self._log_path)
        ).grid(row=6, column=0, columnspan=2, pady=(16, 0), sticky="w")

    def _select_input(self) -> None:
        path = filedialog.askopenfilename(
            title="PMXファイルを選択",
            filetypes=[("PMX", "*.pmx")],
        )
        if path:
            self._input_path.set(path)
            if not self._output_path.get():
                output_path = Path(path).with_suffix(DEFAULT_OUTPUT_SUFFIX)
                self._output_path.set(str(output_path))

    def _select_output(self) -> None:
        path = filedialog.asksaveasfilename(
            title="出力VRMファイルを指定",
            defaultextension=DEFAULT_OUTPUT_SUFFIX,
            filetypes=[("VRM", "*.vrm")],
        )
        if path:
            self._output_path.set(path)

    def _select_external_tool(self) -> None:
        path = filedialog.askopenfilename(
            title="外部コンバータを選択",
            filetypes=[("Executable", "*")],
        )
        if path:
            self._external_tool_path.set(path)

    def _run_conversion(self) -> None:
        options = self._build_options()
        if options is None:
            return

        self._logger.info("Starting conversion")
        converter = Converter(options)
        result = converter.run()
        if result.success:
            messagebox.showinfo(APP_NAME, result.message)
        else:
            messagebox.showerror(APP_NAME, result.message)

    def _build_options(self) -> ConversionOptions | None:
        input_path = self._input_path.get().strip()
        output_path = self._output_path.get().strip()
        if not input_path:
            messagebox.showerror(APP_NAME, "PMXファイルを指定してください。")
            return None
        if not output_path:
            messagebox.showerror(APP_NAME, "出力ファイルを指定してください。")
            return None

        input_file = Path(input_path)
        output_file = Path(output_path)
        if input_file.suffix.lower() != ".pmx":
            messagebox.showerror(APP_NAME, "PMXファイルを指定してください。")
            return None
        if output_file.suffix.lower() != DEFAULT_OUTPUT_SUFFIX:
            messagebox.showerror(APP_NAME, "出力ファイルは .vrm で指定してください。")
            return None

        external_tool = None
        if self._use_external_tool.get():
            tool_path = self._external_tool_path.get().strip()
            if not tool_path:
                messagebox.showerror(
                    APP_NAME, "外部コンバータのパスを指定してください。"
                )
                return None
            external_tool = Path(tool_path)

        return ConversionOptions(
            input_pmx=input_file,
            output_vrm=output_file,
            use_external_tool=self._use_external_tool.get(),
            external_tool_path=external_tool,
        )


if __name__ == "__main__":
    app = App()
    app.mainloop()
