"""WindowsOS 1.1: "Read text" on the PC, with the OCR Windows already has (Windows.Media.Ocr).

Python has no WinRT binding in the venv and nothing is installed for this: Windows PowerShell 5.1
loads the WinRT types itself. The script goes in -EncodedCommand (no script file, so the execution
policy is not involved), the image in a private temporary folder, the text back on stdout as UTF-8.
Nothing leaves the PC.

Real limits (MEDIDO 22/11 on this PC: one recogniser installed, pt-BR; MaxImageDimension 10000):
- Windows recognises only the languages whose OCR pack is installed (Settings > Time & language >
  Language > language > Optional features). Without one for the asked language: "no_engine", no
  fallback to another engine.
- Images over MaxImageDimension on a side are scaled down first (small text may be lost).
- Lines come in reading order of the recogniser; columns and tables are not rebuilt.
"""

import base64
import os
import subprocess
import tempfile

MAX_SIDE = 10000
TIMEOUT = 30

_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, [Type]$type) {
  $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $task.Wait(-1); $task.Result }
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
if ($env:WOS_OCR_LANG) {
  $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($env:WOS_OCR_LANG))
} else { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $engine) { [Console]::Out.Write('WOS_OCR_NO_ENGINE'); exit 3 }
$file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($env:WOS_OCR_PNG)) ([Windows.Storage.StorageFile])
$stream = Wait-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Wait-Op ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$result = Wait-Op ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$stream.Dispose()
[Console]::Out.Write((($result.Lines | ForEach-Object { $_.Text }) -join "`n"))
"""


def encoded_script():
    return base64.b64encode(_SCRIPT.encode("utf-16-le")).decode("ascii")


def powershell_path(environ=None):
    """Windows PowerShell from System32, not whatever `powershell.exe` the PATH finds first."""
    environ = os.environ if environ is None else environ
    root = environ.get("SystemRoot") or environ.get("windir") or r"C:\Windows"
    return os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def command():
    return [powershell_path(), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded_script()]


def read_result(returncode, stdout):
    """(status, text) from the PowerShell run: "ok", "no_engine" or "failed"."""
    text = stdout.decode("utf-8", "replace").lstrip("﻿")
    if returncode == 3 and text.startswith("WOS_OCR_NO_ENGINE"):
        return "no_engine", ""
    if returncode != 0:
        return "failed", ""
    return "ok", "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip()


def fit(image):
    """A QImage no larger than the recogniser takes."""
    from PySide6.QtCore import Qt

    if max(image.width(), image.height()) <= MAX_SIDE:
        return image
    return image.scaled(MAX_SIDE, MAX_SIDE, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation)


def recognise(image, language=None, run=subprocess.run, timeout=TIMEOUT):
    """(status, text) for a QImage. status: "ok", "no_engine" (no OCR pack for the language),
    "failed" (PowerShell error or timeout) or "unavailable" (not Windows)."""
    if os.name != "nt":
        return "unavailable", ""
    with tempfile.TemporaryDirectory(prefix="wos-ocr-", ignore_cleanup_errors=True) as folder:
        path = os.path.join(folder, "captura.png")
        if not fit(image).save(path, "PNG"):
            return "failed", ""
        env = dict(os.environ, WOS_OCR_PNG=path)
        env.pop("WOS_OCR_LANG", None)
        if language:
            env["WOS_OCR_LANG"] = language
        try:
            done = run(command(), capture_output=True, env=env, timeout=timeout,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.TimeoutExpired):
            return "failed", ""
        return read_result(done.returncode, done.stdout)
