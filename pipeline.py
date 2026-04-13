"""
pipeline.py — Top-level 5-stage runner.

Stage 1: Parse          → md_parser.py
Stage 2: Orchestrate    → Gemma 4 (orchestrator/) calls 4 specialists
Stage 3: Generate Assets → matplotlib charts/tables/infographics
Stage 4: Build PPTX     → python-pptx + Slide Master
Stage 5: Verify & Save  → Gemma 4 final quality gate
"""
from __future__ import annotations

import os
import re
import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import TEMP_ASSETS_DIR, OUTPUT_DIR, NVIDIA_API_KEY
from parser.md_parser import parse_markdown, ParsedDocument, NumericFact
from planner.content_planner import plan_slides_fallback, compute_target_slide_count
from planner.slide_schema import SlidePlan, SlideSpec
from assets.chart_generator import generate_chart, chart_data_from_table, ChartData
from builder.pptx_builder import build_pptx, validate_output, AssetBundle
from builder.template_designer import design_template, detect_domain, TemplateTheme
from assets.chart_generator import (
    generate_chart, generate_mini_chart, chart_data_from_table,
    extract_chart_data_from_text, ChartData,
)
from assets.infographic import (
    generate_process_flow, generate_timeline,
    generate_comparison, generate_stats_block,
    generate_kpi_row, generate_radial_progress, generate_bullet_bars,
)
from utils.file_validator import validate_input_file, validate_master_file
from utils.logger import log_stage, log_info, log_warning, log_success


@dataclass
class PipelineResult:
    output_path: str
    slide_count: int
    validation: dict
    used_ai_orchestrator: bool = False


class Pipeline:
    def __init__(self, master_path: Optional[str] = None, verbose: bool = False):
        # master_path is now OPTIONAL — None means programmatic template generation
        if master_path and str(master_path).strip():
            try:
                self.master_path = str(validate_master_file(master_path))
            except Exception:
                log_warning(f"  Legacy master not found: {master_path} — using programmatic template.")
                self.master_path = None
        else:
            self.master_path = None
        self.verbose = verbose

    # ── Public API ─────────────────────────────────────────────────────────

    def run(self, input_path: str, output_path: str,
            target_slides: Optional[int] = None) -> PipelineResult:

        md_path = validate_input_file(input_path)

        # ── Stage 1: Parse ──────────────────────────────────────────────────
        log_stage("Stage 1 — Parsing Markdown")
        doc = parse_markdown(str(md_path))
        log_info(f"  Title: {doc.title!r} | Sections: {len(doc.sections)} "
                 f"| Words: {doc.word_count} | Complexity: {doc.estimated_complexity}")

        # ── Stage 2: Orchestrate (Gemma 4 + specialists + template design) ────
        log_stage("Stage 2 — AI Orchestration (Gemma 4 + Specialist Models)")
        plan, theme, used_ai = self._orchestrate(doc, target_slides)
        log_info(f"  [Template] Domain={theme.domain!r} "
                 f"Primary={theme.palette['primary']} Accent={theme.palette['accent']}")

        # ── Stage 2b: Gemma 4 Verification pass ─────────────────────────────
        if used_ai and NVIDIA_API_KEY:
            log_stage("Stage 2b — Gemma 4 Verification Pass")
            try:
                from orchestrator.verifier import verify_slide_plan
                verify_slide_plan(plan)
            except Exception as exc:
                log_warning(f"  Verifier skipped: {exc}")

        # ── Stage 3: Generate Assets ─────────────────────────────────────────
        log_stage("Stage 3 — Generating Visual Assets")
        assets = self._generate_assets(doc, plan, md_path.stem, theme=theme)

        # ── Stage 4: Build PPTX (using programmatic original template) ───────
        log_stage("Stage 4 — Building PPTX")
        out_path = self._resolve_output(output_path, md_path.stem)
        build_pptx(theme, plan, assets, out_path, input_md_path=str(md_path))

        # ── Stage 5: Validate ────────────────────────────────────────────────
        log_stage("Stage 5 — Validating Output")
        report = validate_output(out_path)
        if report["valid"]:
            log_success(f"  Valid: {report['slide_count']} slides, no empty slides.")
        else:
            log_warning(f"  Issues: {report}")

        return PipelineResult(
            output_path=out_path,
            slide_count=report["slide_count"],
            validation=report,
            used_ai_orchestrator=used_ai,
        )

    def run_batch(self, input_dir: str, output_dir: str,
                  target_slides: Optional[int] = None) -> list[PipelineResult]:
        md_files = list(Path(input_dir).glob("*.md"))
        log_info(f"Batch mode: {len(md_files)} files in {input_dir}")
        results = []
        for md in md_files:
            log_stage(f"Processing: {md.name}")
            try:
                r = self.run(str(md), output_dir, target_slides)
                results.append(r)
            except Exception as exc:
                log_warning(f"FAILED {md.name}: {exc}")
        return results

    # ── Orchestration (AI or fallback) ──────────────────────────────────────

    def _orchestrate(self, doc: ParsedDocument,
                     target_slides: Optional[int]) -> tuple:
        """Returns (SlidePlan, TemplateTheme, used_ai_bool)"""
        if NVIDIA_API_KEY:
            try:
                from orchestrator.gemma_orchestrator import run_orchestrator
                plan, theme = run_orchestrator(doc, target_slides)
                return plan, theme, True
            except Exception as exc:
                log_warning(f"  AI orchestrator failed ({exc}) — using rule-based fallback.")
        else:
            log_warning("  No NVIDIA_API_KEY — using rule-based fallback planner.")

        # Fallback: generate theme from auto-detected domain
        auto_domain = detect_domain(doc.title,
                                    doc.sections[0].content[:500] if doc.sections else "")
        theme = design_template(domain=auto_domain, tone="professional")
        t    = target_slides or compute_target_slide_count(doc)
        plan = plan_slides_fallback(doc, t)
        return plan, theme, False

    # ── Asset generation ────────────────────────────────────────────────────

    def _generate_assets(self, doc: ParsedDocument, plan: SlidePlan,
                          stem: str, theme: Optional["TemplateTheme"] = None) -> AssetBundle:
        """
        Generate ALL visual assets: charts, tables, infographics, mini-charts.
        Theme palette is propagated so every visual matches the slide design.
        """
        bundle = AssetBundle()
        tmp    = TEMP_ASSETS_DIR / stem
        tmp.mkdir(parents=True, exist_ok=True)

        pal   = theme.chart_palette() if theme else None
        bg    = theme.bg_hex()        if theme else "#FFFFFF"

        table_by_title = {t.title: t for t in doc.all_tables}
        numeric_data   = doc.all_numeric_data

        # ── 1. Typed slides (chart / table / infographic) ────────────────────
        for spec in plan.slides:
            if spec.slide_type == "chart" and spec.data_ref:
                path = self._make_chart(spec, table_by_title, numeric_data,
                                        tmp, pal, bg, size="full")
                if path:
                    bundle.charts[spec.data_ref] = path

            elif spec.slide_type == "table" and spec.data_ref:
                table = table_by_title.get(spec.data_ref)
                if table:
                    path = str(tmp / f"table_{_safe(spec.data_ref)}.png")
                    try:
                        from assets.table_generator import generate_table_image
                        generate_table_image(table, path)
                        bundle.tables[spec.data_ref] = path
                        log_info(f"  Table image: {Path(path).name}")
                    except Exception as e:
                        log_warning(f"  Table failed: {e}")

            elif spec.slide_type == "infographic":
                path = self._make_infographic(spec, doc, tmp, pal, bg)
                if path:
                    key = spec.data_ref or f"infographic_{spec.index}"
                    bundle.infographics[key] = path

        # ── 2. Auto mini-charts for content slides with numeric context ───────
        section_map = {s.title.lower(): s for s in doc.sections}
        for spec in plan.slides:
            if spec.slide_type not in ("content", "exec_summary"):
                continue
            if f"mini_{spec.index}" in bundle.charts:
                continue  # already have one

            # Try to extract chart data from content points or doc section
            section = section_map.get(spec.title.lower())
            raw_text = " | ".join(spec.content_points or [])
            if section:
                raw_text += " " + section.content[:800]

            cd = extract_chart_data_from_text(raw_text,
                                              title=spec.title, palette=pal)
            if cd and len(cd.values) >= 3:
                path = str(tmp / f"mini_{spec.index}.png")
                try:
                    chart_type = "horizontal_bar" if len(cd.labels) > 4 else "bar"
                    generate_mini_chart(chart_type, cd, path, bg_color=bg)
                    bundle.charts[f"mini_{spec.index}"] = path
                    log_info(f"  Mini-chart (slide {spec.index}): {Path(path).name}")
                except Exception as e:
                    log_warning(f"  Mini-chart failed (slide {spec.index}): {e}")

        # ── 3. Generate table images for ALL doc tables ────────────────────────
        for table in doc.all_tables[:8]:
            key = _safe(table.title)
            if key not in bundle.tables:
                path = str(tmp / f"table_{key}.png")
                try:
                    from assets.table_generator import generate_table_image
                    generate_table_image(table, path)
                    bundle.tables[table.title] = path
                    log_info(f"  Table image (auto): {Path(path).name}")
                except Exception as e:
                    log_warning(f"  Table auto-gen failed ({table.title}): {e}")

        # ── 4. Exec summary: KPI row + stats block ─────────────────────────────
        if numeric_data:
            stats6 = [(n.value, n.context[:28]) for n in numeric_data[:6]]
            path = str(tmp / "exec_stats.png")
            try:
                generate_stats_block(stats6, path,
                                     title="Key Metrics", palette=pal, bg=bg)
                bundle.infographics["exec_stats"] = path
                log_info(f"  Stats block: {Path(path).name}")
            except Exception as e:
                log_warning(f"  Stats block failed: {e}")

            # KPI row (compact 5-metric ribbon)
            kpi_stats = [(n.value, n.context[:22], "") for n in numeric_data[:5]]
            path_kpi = str(tmp / "kpi_row.png")
            try:
                generate_kpi_row(kpi_stats, path_kpi,
                                 title="", palette=pal, bg=bg)
                bundle.infographics["kpi_row"] = path_kpi
                log_info(f"  KPI row: {Path(path_kpi).name}")
            except Exception as e:
                log_warning(f"  KPI row failed: {e}")

        # ── 5. Bullet bars for sections with proportion data ────────────────────
        for sec in doc.sections[:12]:
            cd = extract_chart_data_from_text(sec.content[:600],
                                              title=sec.title, palette=pal)
            if cd and len(cd.values) >= 3:
                path = str(tmp / f"bars_{_safe(sec.title)}.png")
                try:
                    items = list(zip(cd.labels, cd.values))[:8]
                    generate_bullet_bars(items, path,
                                         title=sec.title,
                                         palette=pal, bg=bg)
                    bundle.infographics[f"bars_{_safe(sec.title)}"] = path
                    log_info(f"  Bullet bars ({sec.title[:30]}): {Path(path).name}")
                except Exception as e:
                    log_warning(f"  Bullet bars failed ({sec.title}): {e}")

        # ── 6. Process flow for roadmap / agenda sections ──────────────────────
        for spec in plan.slides:
            if spec.slide_type in ("agenda", "infographic") and spec.content_points:
                if len(spec.content_points) >= 3:
                    path = str(tmp / f"procflow_{spec.index}.png")
                    try:
                        generate_process_flow(
                            spec.content_points[:6], path,
                            title=spec.title, palette=pal, bg=bg)
                        bundle.infographics[f"procflow_{spec.index}"] = path
                        log_info(f"  Process flow (slide {spec.index}): {Path(path).name}")
                    except Exception as e:
                        log_warning(f"  Process flow failed: {e}")

        return bundle

    def _make_chart(self, spec: SlideSpec, table_by_title: dict,
                    numeric_data: list, tmp: Path,
                    palette=None, bg: str = "#FFFFFF",
                    size: str = "full") -> Optional[str]:
        table = table_by_title.get(spec.data_ref)
        if table:
            cdata = chart_data_from_table(table, palette=palette)
        elif numeric_data:
            facts = numeric_data[:8]
            cdata = ChartData(
                labels=[n.context[:22] for n in facts],
                values=self._parse_values(facts),
                title=spec.title,
                palette=palette or [],
            )
        else:
            return None

        cdata.title = spec.title
        chart_type  = spec.chart_type or "bar"
        path = str(tmp / f"chart_{_safe(spec.data_ref or spec.title)}.png")
        try:
            if size == "mini":
                from assets.chart_generator import generate_mini_chart
                generate_mini_chart(chart_type, cdata, path, bg_color=bg)
            else:
                generate_chart(chart_type, cdata, path, bg_color=bg)
            log_info(f"  Chart ({chart_type}): {Path(path).name}")
            return path
        except Exception as e:
            log_warning(f"  Chart failed: {e}")
            return None

    def _make_infographic(self, spec: SlideSpec, doc: ParsedDocument,
                           tmp: Path, palette=None, bg: str = "#FFFFFF") -> Optional[str]:
        itype = spec.infographic_type or "stats_block"
        path  = str(tmp / f"infographic_{spec.index}_{itype}.png")
        try:
            if itype == "process_flow":
                steps = spec.content_points or ["Step 1", "Step 2", "Step 3"]
                generate_process_flow(steps, path, title=spec.title,
                                      palette=palette, bg=bg)
            elif itype == "timeline":
                pts    = spec.content_points or ["Phase 1", "Phase 2", "Phase 3"]
                labels = [f"T{i+1}" for i in range(len(pts))]
                generate_timeline(pts, labels, path, title=spec.title,
                                  palette=palette, bg=bg)
            elif itype == "comparison":
                pts   = spec.content_points or ["Feature A", "Feature B"]
                feats = [(p, True, False) for p in pts[:5]]
                generate_comparison("Option A", "Option B", feats, path,
                                    title=spec.title, palette=palette, bg=bg)
            elif itype == "stats_block":
                facts = doc.all_numeric_data[:6]
                stats = [(n.value, n.context[:25]) for n in facts] or [("N/A", "No data")]
                generate_stats_block(stats, path, title=spec.title,
                                     palette=palette, bg=bg)
            else:
                facts = doc.all_numeric_data[:6]
                stats = [(n.value, n.context[:25]) for n in facts] or [("N/A", "No data")]
                generate_stats_block(stats, path, title=spec.title,
                                     palette=palette, bg=bg)

            log_info(f"  Infographic ({itype}): {Path(path).name}")
            return path
        except Exception as e:
            log_warning(f"  Infographic failed: {e}")
            return None

    @staticmethod
    def _parse_values(facts) -> list[float]:
        vals = []
        for n in facts:
            raw = re.sub(r'[^\d.\-]', '', n.value)
            try:
                vals.append(float(raw))
            except ValueError:
                vals.append(0.0)
        return vals

    @staticmethod
    def _resolve_output(output_path: str, stem: str) -> str:
        p = Path(output_path)
        if p.suffix.lower() == ".pptx":
            return str(p)
        p.mkdir(parents=True, exist_ok=True)
        return str(p / f"{stem}.pptx")


def _safe(name: str) -> str:
    return re.sub(r'[^\w\-]', '_', name)[:40]
