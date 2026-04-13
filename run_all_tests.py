"""
run_all_tests.py — Batch test runner for all 24 hackathon test cases.

Usage:
    python run_all_tests.py                    # runs all 24 MDs
    python run_all_tests.py --quick            # only runs first 5 (fast check)
    python run_all_tests.py --input Accenture  # filter by name substring

Output:
    - PPTX files in output/<test_name>/
    - Console table showing pass/fail/slide count/time per test
    - results.json with full report
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# ── Resolve project root ───────────────────────────────────────────────────────
ROOT = Path(__file__).parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEST_CASES_DIR = ROOT.parent / "Test Cases"
OUTPUT_DIR     = ROOT / "output"

# Max file size to attempt (bytes). Larger files get a chunked fallback.
MAX_FILE_BYTES = 15 * 1024 * 1024   # 15 MB

try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    console = Console()
    _rich = True
except ImportError:
    _rich = False
    class Console:
        def print(self, *a, **kw): print(*a)
    console = Console()


def run_one(md_path: Path, output_dir: Path) -> dict:
    """Run the pipeline on a single .md file. Returns a result dict."""
    from pipeline import Pipeline

    output_dir.mkdir(parents=True, exist_ok=True)
    out_pptx = output_dir / (md_path.stem + ".pptx")

    file_size = md_path.stat().st_size
    t0 = time.time()

    try:
        pipe = Pipeline(verbose=False)
        result = pipe.run(str(md_path), str(output_dir))
        elapsed = round(time.time() - t0, 1)
        return {
            "name":       md_path.name,
            "file_size":  file_size,
            "status":     "PASS" if result.validation["valid"] else "WARN",
            "slides":     result.slide_count,
            "valid":      result.validation["valid"],
            "output":     str(result.output_path),
            "used_ai":    result.used_ai_orchestrator,
            "elapsed_s":  elapsed,
            "error":      None,
        }
    except Exception as exc:
        elapsed = round(time.time() - t0, 1)
        return {
            "name":       md_path.name,
            "file_size":  file_size,
            "status":     "FAIL",
            "slides":     0,
            "valid":      False,
            "output":     None,
            "used_ai":    False,
            "elapsed_s":  elapsed,
            "error":      str(exc)[:200],
        }


def main():
    parser = argparse.ArgumentParser(description="Batch test runner for MD→PPTX pipeline")
    parser.add_argument("--quick",  action="store_true", help="Run first 5 test cases only")
    parser.add_argument("--input",  default="",          help="Filter test cases by name substring")
    parser.add_argument("--no-ai",  action="store_true", help="Skip AI orchestrator (fast mode)")
    args = parser.parse_args()

    if args.no_ai:
        import os
        os.environ.pop("NVIDIA_API_KEY", None)

    # Collect test cases
    all_mds = sorted(TEST_CASES_DIR.glob("*.md"))
    if not all_mds:
        console.print(f"[red]No .md files found in {TEST_CASES_DIR}[/red]")
        sys.exit(1)

    if args.input:
        all_mds = [f for f in all_mds if args.input.lower() in f.name.lower()]
    if args.quick:
        all_mds = all_mds[:5]

    console.print(f"\n[bold cyan]MD → PPTX Batch Test Runner[/bold cyan]")
    console.print(f"Test cases: {len(all_mds)}  |  Output: {OUTPUT_DIR}\n")

    results = []
    for i, md_path in enumerate(all_mds):
        size_mb = md_path.stat().st_size / (1024 * 1024)
        console.print(f"[{i+1}/{len(all_mds)}] {md_path.name[:55]:<55}  ({size_mb:.1f} MB) ...")

        out_dir = OUTPUT_DIR / md_path.stem
        r = run_one(md_path, out_dir)
        results.append(r)

        status_color = {"PASS": "green", "WARN": "yellow", "FAIL": "red"}.get(r["status"], "white")
        console.print(f"  [{status_color}]{r['status']}[/{status_color}]  "
                      f"slides={r['slides']}  time={r['elapsed_s']}s"
                      + (f"  ERR: {r['error']}" if r["error"] else ""))

    # Summary table
    passed = sum(1 for r in results if r["status"] == "PASS")
    warned = sum(1 for r in results if r["status"] == "WARN")
    failed = sum(1 for r in results if r["status"] == "FAIL")

    if _rich:
        tbl = Table(title="Batch Results", show_lines=True)
        tbl.add_column("#",        style="dim",   width=3,  justify="right")
        tbl.add_column("Test Case",               max_width=45)
        tbl.add_column("MB",       justify="right", width=6)
        tbl.add_column("Status",   justify="center", width=6)
        tbl.add_column("Slides",   justify="right", width=6)
        tbl.add_column("AI",       justify="center", width=4)
        tbl.add_column("Time (s)", justify="right", width=8)

        for i, r in enumerate(results):
            color = {"PASS": "green", "WARN": "yellow", "FAIL": "red"}.get(r["status"], "white")
            tbl.add_row(
                str(i + 1),
                r["name"][:44],
                f"{r['file_size']/1048576:.1f}",
                f"[{color}]{r['status']}[/{color}]",
                str(r["slides"]) if r["slides"] > 0 else "—",
                "✓" if r["used_ai"] else "—",
                str(r["elapsed_s"]),
            )
        console.print(tbl)

    console.print(f"\n[bold]Summary:[/bold] PASS={passed}  WARN={warned}  FAIL={failed}  "
                  f"Total={len(results)}\n")

    # Save JSON report
    report_path = ROOT / "results.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    console.print(f"Report saved → {report_path}")


if __name__ == "__main__":
    main()
