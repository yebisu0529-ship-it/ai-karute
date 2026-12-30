"""Print a self-contained AI Karte report with a locally installed browser."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Optional


def find_browser() -> Optional[str]:
    override = os.environ.get("AI_KARUTE_BROWSER")
    if override:
        return shutil.which(override)
    for name in ("google-chrome", "google-chrome-stable", "chrome", "msedge",
                 "microsoft-edge", "chromium", "chromium-browser"):
        executable = shutil.which(name)
        if executable:
            return executable
    for path in (
        "C:/Program Files/Google/Chrome/Application/chrome.exe",
        "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
        "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
        os.path.expandvars("%LOCALAPPDATA%/Google/Chrome/Application/chrome.exe"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ):
        if Path(path).is_file():
            return path
    return None


def valid_pdf(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size <= 10 * 1024:
        return False
    with path.open("rb") as stream:
        return stream.read(5) == b"%PDF-"


def render_pdf(report: Path, out_pdf: Path) -> bool:
    browser = find_browser()
    if not browser or not report.is_file() or report.resolve() == out_pdf.resolve():
        return False
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_pdf.parent) as work:
        for i, mode in enumerate(("--headless=new", "--headless")):
            candidate = Path(work) / f"report-{i}.pdf"
            with tempfile.TemporaryDirectory() as profile:
                command = [
                    browser, mode, "--disable-gpu", "--no-first-run",
                    "--no-default-browser-check", "--disable-background-networking",
                    "--disable-sync", "--no-pdf-header-footer", "--virtual-time-budget=8000",
                    f"--user-data-dir={profile}", f"--print-to-pdf={candidate}",
                    report.resolve().as_uri(),
                ]
                try:
                    result = subprocess.run(command, timeout=60, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.DEVNULL)
                except (OSError, subprocess.TimeoutExpired):
                    continue
            if result.returncode == 0 and valid_pdf(candidate):
                candidate.replace(out_pdf)
                return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--out-pdf", type=Path, required=True)
    parser.add_argument("--require-pdf", action="store_true")
    args = parser.parse_args()
    out_pdf = args.out_pdf.absolute()
    try:
        if render_pdf(args.report, out_pdf):
            print(out_pdf)
            return 0
    except OSError as error:
        print(error, file=sys.stderr)
    print("PDFを自動生成できませんでした。HTML内の『PDFとして保存 / 印刷』ボタンからA4 PDF化できます。",
          file=sys.stderr)
    return 1 if args.require_pdf else 0


if __name__ == "__main__":
    sys.exit(main())
