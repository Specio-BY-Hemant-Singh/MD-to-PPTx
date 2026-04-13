"""
main.py — CLI entry point for the MD → PPTX pipeline.

Usage examples:
  python main.py -i report.md -o output/
  python main.py -i report.md -o output/report.pptx -m assets/slide_masters/Template.pptx -s 12 --verbose
  python main.py --batch test_cases/ -o output/ -m assets/slide_masters/Template.pptx
"""
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

# Master template is now OPTIONAL — we generate original templates programmatically.
# Kept for legacy support: if provided, it is used as base layout reference (slide count hints only).
_LEGACY_MASTER_HINT = None


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("--input",   "-i", "input_path",  required=False,
              help="Path to .md file (single mode).")
@click.option("--output",  "-o", "output_path", required=True,
              help="Output .pptx path or directory.")
@click.option("--master",  "-m", "master_path", default=None, show_default=False,
              help="[Optional] Path to legacy Slide Master .pptx. If omitted, an original \n"
                   "programmatic template is generated automatically (recommended).")
@click.option("--slides",  "-s", "target_slides", default=None, type=int,
              help="Target slide count (10–15).")
@click.option("--batch",   "-b", "batch_dir",   default=None,
              help="Directory of .md files to process in batch.")
@click.option("--verbose", is_flag=True, help="Enable verbose logging.")
def main(input_path, output_path, master_path, target_slides, batch_dir, verbose):
    """MD → PPTX  |  AI-powered Markdown to PowerPoint generator."""
    console.print(Panel.fit(
        "[bold cyan]MD -> PPTX Generator[/bold cyan]\n"
        "[dim]Hackathon: Code EZ - Master of Agents[/dim]",
        border_style="cyan"
    ))

    # Validate slide count range
    if target_slides is not None and not (10 <= target_slides <= 15):
        console.print("[bold red]--slides must be between 10 and 15.[/bold red]")
        sys.exit(1)

    # Import pipeline here so click help works even before deps install
    from pipeline import Pipeline

    try:
        pipeline = Pipeline(master_path=master_path, verbose=verbose)

        if batch_dir:
            results = pipeline.run_batch(batch_dir, output_path, target_slides)
            _print_batch_report(results)

        elif input_path:
            result = pipeline.run(input_path, output_path, target_slides)
            console.print(Panel(
                f"[green]✓ Generated:[/green] {result.output_path}\n"
                f"[cyan]Slides:[/cyan] {result.slide_count}\n"
                f"[cyan]Valid:[/cyan] {result.validation['valid']}",
                title="Done", border_style="green"
            ))

        else:
            console.print("[bold red]Provide --input or --batch.[/bold red]")
            sys.exit(1)

    except Exception as exc:
        console.print(f"[bold red]Pipeline error:[/bold red] {exc}")
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


def _print_batch_report(results) -> None:
    tbl = Table(title="Batch Results", show_lines=True)
    tbl.add_column("File",     style="cyan",  max_width=50)
    tbl.add_column("Slides",   justify="right")
    tbl.add_column("Valid",    justify="center")
    for r in results:
        tbl.add_row(
            Path(r.output_path).name,
            str(r.slide_count),
            "✓" if r.validation["valid"] else "✗"
        )
    console.print(tbl)


if __name__ == "__main__":
    main()
