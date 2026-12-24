"""The desktop front end: image in, Order and Invoice out, with live evidence.

Redesigned two-tone desktop layout:
- Left obsidian navigation rail: brand identity, source order preview,
  interactive 3-stage pipeline stepper, and primary/step actions.
- Right light-neutral workspace: segmented top bar, KPI summary cards, and
  focused views for OCR transcription, Groq validation + Decimal
  reconciliation, and live Fakturama automation evidence.

All slow work runs on a daemon worker thread communicating strictly through
`self.q`; widgets are only ever touched from `_pump`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import queue
import subprocess
import sys
import threading
import traceback
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ..config import SETTINGS
from . import theme
from .widgets import (
    Card,
    Chip,
    ErrorBanner,
    Metric,
    MonoPanel,
    RoundedButton,
    SegmentedControl,
    SmoothProgressBar,
    StageItem,
    SummaryTile,
    make_brand_icon,
    open_image_lightbox,
    rounded_thumbnail,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_IMAGE = REPO_ROOT / "fixtures" / "sample_order.png"
CACHE_DIR = REPO_ROOT / "out" / "extraction-cache"

STAGES = (
    (1, "OCR Extraction", "Python OCR · EasyOCR / Tesseract"),
    (2, "Order Validation", "Groq schema · Decimal checks"),
    (3, "Fakturama Run", "Order → linked Invoice"),
)

PANEL_META = {
    1: ("OCR Extraction", "Raw text transcription with spatial layout preserved"),
    2: ("Order Validation", "Structured Groq extraction, Decimal reconciliation, and LLM corrections"),
    3: ("Fakturama Automation", "Live spec-referenced execution, logs, evidence, and DB verification"),
}


class _CancelledByUser(Exception):
    """Raised cleanly at step boundaries when the operator clicks Stop."""


class _QueueLogHandler(logging.Handler):
    """Thread-safe logging handler forwarding f2c log lines into the GUI queue."""

    def __init__(self, post_fn):
        super().__init__(level=logging.INFO)
        self._post = post_fn
        self.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._post("log", (record.levelname, self.format(record)))
        except Exception:
            pass


def _detect_fakturama_window() -> Optional[str]:
    """Fast, non-blocking Win32 check for an open Fakturama SWT main window."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import win32gui

        found: List[str] = []

        def _enum(hwnd, _extra):
            if not win32gui.IsWindowVisible(hwnd):
                return True
            cls = win32gui.GetClassName(hwnd) or ""
            title = win32gui.GetWindowText(hwnd) or ""
            if cls.startswith("SWT_Window") and "fakturama" in title.lower():
                found.append(title)
                return False
            return True

        win32gui.EnumWindows(_enum, None)
        return found[0] if found else None
    except Exception:
        return None


def _file_sha256_prefix(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


# --------------------------------------------------------------------------- #
def _norm(s: Any) -> str:
    """Comparison form used to ask 'did the OCR actually read this?'."""
    import re

    return re.sub(r"[\s,]+", "", str(s)).casefold()


class App:
    def __init__(
        self,
        image: Optional[Path] = None,
        auto_run: bool = False,
        geometry_file: Optional[Path] = None,
    ):
        theme.enable_dpi_awareness()

        self.geometry_file = Path(geometry_file) if geometry_file else None
        self.root = tk.Tk()
        self.root.title("Fakturama Image-to-Cash")
        self.root.minsize(1080, 680)
        self._fit_to_screen(1420, 860)
        self.fonts = theme.apply(self.root)

        self.q: "queue.Queue[Tuple[str, Any]]" = queue.Queue()
        self.worker: Optional[threading.Thread] = None
        self._cancel_event = threading.Event()
        self._log_handler: Optional[_QueueLogHandler] = None
        self._last_report: Optional[Dict[str, Any]] = None
        self._right_tab: int = 1  # 1=Evidence, 2=Final Results, 3=Live Log

        self.image_path: Optional[Path] = None
        self.ocr_result = None          # f2c.extract.ocr.OcrResult
        self.ocr_layout: str = ""
        self.ocr_plain: str = ""
        self.raw: Optional[Dict[str, Any]] = None
        self.doc = None                 # f2c.models.OrderDoc
        self.run_dir: Optional[Path] = None
        self.shots: Dict[str, str] = {}   # step index -> screenshot path
        self._current_shot_path: Optional[Path] = None
        self._preview_img = None
        self._thumb_img = None
        self._brand_img = None
        self._active_panel: int = 1
        self._step_details: Dict[str, Dict[str, Any]] = {}

        self._build()
        self._pump()
        self._poll_fakturama_status()
        if self.geometry_file is not None:
            self.root.after(700, self._write_geometry)
            self.root.after(1000, self._state_tick)

        chosen = Path(image) if image else (DEFAULT_IMAGE if DEFAULT_IMAGE.exists() else None)
        if chosen:
            self._set_image(Path(chosen))
        if auto_run and chosen:
            self.root.after(400, self.run_all)

    def _fit_to_screen(self, width: int, height: int) -> None:
        """Size and center the window cleanly inside the usable desktop area."""
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(width, screen_w - 60)
        height = min(height, screen_h - 90)
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2 - 20)
        self.root.geometry("%dx%d+%d+%d" % (width, height, x, y))

    # ------------------------------------------------------------------ #
    # layout
    # ------------------------------------------------------------------ #
    def _build(self) -> None:
        shell = tk.Frame(self.root, bg=theme.PAGE)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, minsize=290)
        shell.columnconfigure(1, weight=1)
        shell.rowconfigure(0, weight=1)

        self._build_sidebar(shell)
        self._build_workspace(shell)

    # -- left obsidian navigation rail ---------------------------------- #
    def _build_sidebar(self, parent) -> None:
        rail = tk.Frame(parent, bg=theme.SIDEBAR_BG, width=290)
        rail.grid(row=0, column=0, sticky="nsew")
        rail.grid_propagate(False)

        # Brand header
        brand_row = tk.Frame(rail, bg=theme.SIDEBAR_BG, padx=18, pady=18)
        brand_row.pack(fill="x")

        try:
            self._brand_img = make_brand_icon(36, bg=theme.SIDEBAR_BG)
            tk.Label(brand_row, image=self._brand_img, bg=theme.SIDEBAR_BG, bd=0).pack(
                side="left", padx=(0, 12)
            )
        except Exception:
            pass

        brand_txt = tk.Frame(brand_row, bg=theme.SIDEBAR_BG)
        brand_txt.pack(side="left", fill="x", expand=True)
        tk.Label(
            brand_txt,
            text="Fakturama",
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_TEXT,
            font=self.fonts.brand,
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            brand_txt,
            text="Image-to-Cash Studio",
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_MUTED,
            font=self.fonts.tiny,
            anchor="w",
        ).pack(anchor="w")

        # Subtle divider
        tk.Frame(rail, bg=theme.SIDEBAR_BORDER, height=1).pack(fill="x", padx=18)

        # Bottom-pinned action dock (packed bottom-up so buttons never clip!)
        dock = tk.Frame(rail, bg=theme.SIDEBAR_BG, padx=16, pady=14)
        dock.pack(side="bottom", fill="x")

        # Environment metadata footer
        ws_name = Path(SETTINGS.workspace).name if SETTINGS.workspace else "default"
        meta = tk.Frame(dock, bg=theme.SIDEBAR_CARD, padx=10, pady=8)
        meta.pack(side="bottom", fill="x", pady=(10, 0))
        tk.Label(
            meta,
            text="OCR: %s  ·  %s" % (SETTINGS.ocr_engine or "auto", SETTINGS.provider),
            bg=theme.SIDEBAR_CARD,
            fg=theme.SIDEBAR_MUTED,
            font=self.fonts.tiny,
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            meta,
            text="Model: %s" % SETTINGS.model,
            bg=theme.SIDEBAR_CARD,
            fg="#B5BDD0",
            font=self.fonts.tiny,
            anchor="w",
        ).pack(anchor="w", pady=(1, 0))
        tk.Label(
            meta,
            text="Workspace: %s" % ws_name,
            bg=theme.SIDEBAR_CARD,
            fg=theme.OK_DARK_FG,
            font=self.fonts.tiny,
            anchor="w",
        ).pack(anchor="w", pady=(1, 0))

        # Individual step buttons
        step_row = tk.Frame(dock, bg=theme.SIDEBAR_BG)
        step_row.pack(side="bottom", fill="x", pady=(8, 0))
        self.btn_ocr = RoundedButton(
            step_row,
            text="1 · OCR",
            command=self.run_ocr,
            variant="rail_subtle",
            fonts=self.fonts,
            height=32,
            radius=8,
            parent_bg=theme.SIDEBAR_BG,
            font=self.fonts.button_sm,
        )
        self.btn_llm = RoundedButton(
            step_row,
            text="2 · Groq",
            command=self.run_llm,
            variant="rail_subtle",
            fonts=self.fonts,
            height=32,
            radius=8,
            parent_bg=theme.SIDEBAR_BG,
            font=self.fonts.button_sm,
        )
        self.btn_ui = RoundedButton(
            step_row,
            text="3 · UI",
            command=self.run_ui,
            variant="rail_subtle",
            fonts=self.fonts,
            height=32,
            radius=8,
            parent_bg=theme.SIDEBAR_BG,
            font=self.fonts.button_sm,
        )
        for i, b in enumerate((self.btn_ocr, self.btn_llm, self.btn_ui)):
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0))
            step_row.columnconfigure(i, weight=1)
        self.btn_llm.state(["disabled"])
        self.btn_ui.state(["disabled"])

        # Primary CTA + Stop Control Row
        cta_row = tk.Frame(dock, bg=theme.SIDEBAR_BG)
        cta_row.pack(side="bottom", fill="x")
        cta_row.columnconfigure(0, weight=1)
        cta_row.columnconfigure(1, minsize=72)

        self.run_button = RoundedButton(
            cta_row,
            text="▶  Run Full Pipeline",
            command=self.run_all,
            variant="primary",
            fonts=self.fonts,
            height=40,
            radius=9,
            parent_bg=theme.SIDEBAR_BG,
        )
        self.run_button.grid(row=0, column=0, sticky="ew")

        self.btn_stop = RoundedButton(
            cta_row,
            text="■ Stop",
            command=self.stop_run,
            variant="danger",
            fonts=self.fonts,
            height=40,
            radius=9,
            parent_bg=theme.SIDEBAR_BG,
            font=self.fonts.button_sm,
        )
        self.btn_stop.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self.btn_stop.state(["disabled"])

        tk.Frame(rail, bg=theme.SIDEBAR_BORDER, height=1).pack(
            side="bottom", fill="x", padx=18
        )

        # Pipeline Navigation Stepper
        nav_wrap = tk.Frame(rail, bg=theme.SIDEBAR_BG, padx=10, pady=10)
        nav_wrap.pack(side="bottom", fill="x")

        tk.Label(
            nav_wrap,
            text="WORKFLOW STAGES",
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_MUTED,
            font=self.fonts.micro,
            anchor="w",
        ).pack(fill="x", padx=10, pady=(0, 6))

        self.stage_items: Dict[int, StageItem] = {}
        for number, name, hint in STAGES:
            item = StageItem(
                nav_wrap, number, name, hint, self.fonts, on_click=self.show_panel
            )
            item.pack(fill="x", pady=(0, 3))
            self.stage_items[number] = item

        tk.Frame(rail, bg=theme.SIDEBAR_BORDER, height=1).pack(
            side="bottom", fill="x", padx=18
        )

        # Source Order Image Card (takes flexible remaining vertical space)
        src_outer = tk.Frame(rail, bg=theme.SIDEBAR_BG, padx=16, pady=12)
        src_outer.pack(side="top", fill="both", expand=True)

        src_head = tk.Frame(src_outer, bg=theme.SIDEBAR_BG)
        src_head.pack(fill="x", pady=(0, 8))
        tk.Label(
            src_head,
            text="SOURCE ORDER",
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_MUTED,
            font=self.fonts.micro,
        ).pack(side="left")
        inspect_lbl = tk.Label(
            src_head,
            text="Enlarge ↗",
            bg=theme.SIDEBAR_BG,
            fg=theme.ACCENT_RAIL,
            font=self.fonts.tiny,
            cursor="hand2",
        )
        inspect_lbl.pack(side="right")
        inspect_lbl.bind("<Button-1>", lambda _e: self._inspect_source_image())

        # Bottom controls inside source section
        self.btn_choose = RoundedButton(
            src_outer,
            text="Choose Order Image…",
            command=self.choose_image,
            variant="rail",
            fonts=self.fonts,
            height=34,
            radius=8,
            parent_bg=theme.SIDEBAR_BG,
            font=self.fonts.button_sm,
        )
        self.btn_choose.pack(side="bottom", fill="x", pady=(8, 0))

        self.image_label = tk.Label(
            src_outer,
            text="No image selected",
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_MUTED,
            font=self.fonts.tiny,
            anchor="w",
        )
        self.image_label.pack(side="bottom", fill="x", pady=(6, 0))

        preview_box = tk.Frame(src_outer, bg=theme.SIDEBAR_CARD, padx=6, pady=6)
        preview_box.pack(side="top", fill="both", expand=True)
        self.preview = tk.Label(
            preview_box,
            bg=theme.SIDEBAR_CARD,
            fg=theme.SIDEBAR_MUTED,
            text="Drop or select an\norder image",
            font=self.fonts.small,
            cursor="hand2",
            bd=0,
        )
        self.preview.pack(fill="both", expand=True)
        self.preview.bind("<Button-1>", lambda _e: self._inspect_source_image())

    # -- right workspace ------------------------------------------------ #
    def _build_workspace(self, parent) -> None:
        right = tk.Frame(parent, bg=theme.PAGE)
        right.grid(row=0, column=1, sticky="nsew")

        # Top workspace header bar
        topbar = tk.Frame(right, bg=theme.SURFACE, padx=22, pady=12)
        topbar.pack(side="top", fill="x")
        tk.Frame(right, bg=theme.BORDER, height=1).pack(side="top", fill="x")

        title_col = tk.Frame(topbar, bg=theme.SURFACE)
        title_col.pack(side="left", fill="x", expand=True)
        self.view_title = tk.Label(
            title_col,
            text=PANEL_META[1][0],
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=self.fonts.title,
            anchor="w",
        )
        self.view_title.pack(anchor="w")
        self.view_sub = tk.Label(
            title_col,
            text=PANEL_META[1][1],
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=self.fonts.small,
            anchor="w",
        )
        self.view_sub.pack(anchor="w", pady=(1, 0))

        controls = tk.Frame(topbar, bg=theme.SURFACE)
        controls.pack(side="right")

        self.segmented = SegmentedControl(
            controls,
            items=[(1, "1 · OCR"), (2, "2 · Validation"), (3, "3 · Automation")],
            fonts=self.fonts,
            on_select=self.show_panel,
        )
        self.segmented.pack(side="left", padx=(0, 12))

        self.status_chip = Chip(
            controls, text="Ready", status="idle", fonts=self.fonts, parent_bg=theme.SURFACE
        )
        self.status_chip.pack(side="left")

        # Footer status bar (packed bottom before expanding workspace host)
        self._build_statusbar(right)

        # Inline non-blocking error banner (hidden until needed)
        self.error_banner = ErrorBanner(right, self.fonts)

        # Expanding panel host
        self.panel_host = tk.Frame(right, bg=theme.PAGE, padx=20, pady=16)
        self.panel_host.pack(side="top", fill="both", expand=True)
        self.panel_host.rowconfigure(0, weight=1)
        self.panel_host.columnconfigure(0, weight=1)

        self.panels = {
            1: self._panel_ocr(self.panel_host),
            2: self._panel_llm(self.panel_host),
            3: self._panel_ui(self.panel_host),
        }
        self.show_panel(1)

    def _build_statusbar(self, parent) -> None:
        tk.Frame(parent, bg=theme.BORDER, height=1).pack(side="bottom", fill="x")
        bar = tk.Frame(parent, bg=theme.SURFACE, padx=20, pady=8)
        bar.pack(side="bottom", fill="x")

        self._status_dot = tk.Canvas(
            bar, width=10, height=10, bg=theme.SURFACE, bd=0, highlightthickness=0
        )
        self._status_dot.pack(side="left", padx=(0, 8))
        self._set_status_dot(theme.IDLE)

        self.status = tk.Label(
            bar,
            text="Ready.",
            bg=theme.SURFACE,
            fg=theme.TEXT_SECONDARY,
            font=self.fonts.small,
            anchor="w",
        )
        self.status.pack(side="left", fill="x", expand=True)

        self.pct_label = tk.Label(
            bar,
            text="0%",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=self.fonts.small_bold,
            width=5,
            anchor="e",
        )
        self.pct_label.pack(side="right", padx=(8, 0))

        self.progress = SmoothProgressBar(bar, length=210, parent_bg=theme.SURFACE)
        self.progress.pack(side="right", padx=(12, 0))

        self.fkt_chip = Chip(
            bar, text="Fakturama: Checking…", status="idle", fonts=self.fonts, parent_bg=theme.SURFACE
        )
        self.fkt_chip.pack(side="right", padx=(10, 0))

    def _set_status_dot(self, color: str) -> None:
        self._status_dot.delete("all")
        self._status_dot.create_oval(1, 1, 9, 9, fill=color, outline="")

    # -- Screen 1: OCR Extraction --------------------------------------- #
    def _panel_ocr(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=theme.PAGE)
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=1)

        # KPI Stat Row
        metrics_row = tk.Frame(frame, bg=theme.PAGE)
        metrics_row.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        self.m_engine = Metric(metrics_row, "OCR Engine", "—", self.fonts, sub="configured backend")
        self.m_words = Metric(metrics_row, "Words Read", "—", self.fonts, sub="detected tokens")
        self.m_conf = Metric(metrics_row, "Mean Confidence", "—", self.fonts, sub="0.80+ target")
        self.m_low = Metric(metrics_row, "Below 0.55", "—", self.fonts, sub="flagged tokens")
        for i, m in enumerate((self.m_engine, self.m_words, self.m_conf, self.m_low)):
            m.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
            metrics_row.columnconfigure(i, weight=1)

        # Main Transcription Card
        card = Card(
            frame,
            title="Spatial OCR Transcription",
            subtitle="Upscaled 2× prior to recognition so single-digit quantities stay intact",
            fonts=self.fonts,
            pad=16,
        )
        card.grid_in(row=1, column=0, sticky="nsew")

        self.btn_copy_ocr = RoundedButton(
            card.header_actions,
            text="Copy text",
            command=self._copy_ocr,
            variant="ghost",
            fonts=self.fonts,
            height=30,
            radius=7,
            width=92,
            parent_bg=theme.SURFACE,
            font=self.fonts.small_bold,
        )
        self.btn_copy_ocr.pack(side="right")

        self.ocr_panel = MonoPanel(card.body, self.fonts, wrap="none", height=22)
        self.ocr_panel.pack(fill="both", expand=True)
        self.ocr_panel.set("Click 'Run Full Pipeline' or '1 · OCR' to extract text from the loaded order image.")
        return frame

    # -- Screen 2: Groq Validation & OrderDoc --------------------------- #
    def _panel_llm(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=theme.PAGE)
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=58, uniform="llm_cols")
        frame.columnconfigure(1, weight=42, uniform="llm_cols")

        # Order Summary Hero Strip
        hero = tk.Frame(frame, bg=theme.PAGE)
        hero.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self.sum_ref = SummaryTile(hero, "Order Reference", self.fonts)
        self.sum_customer = SummaryTile(hero, "Customer", self.fonts)
        self.sum_total = SummaryTile(hero, "Order Total", self.fonts)
        self.sum_payment = SummaryTile(hero, "Payment", self.fonts)
        for i, tile in enumerate((self.sum_ref, self.sum_customer, self.sum_total, self.sum_payment)):
            tile.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
            hero.columnconfigure(i, weight=1)

        # Left: Structured Fields Treeview
        left = Card(
            frame,
            title="Structured Order Fields",
            subtitle="Groq tool-call output mapped into typed OrderDoc",
            fonts=self.fonts,
            pad=16,
        )
        left.grid_in(row=1, column=0, sticky="nsew", padx=(0, 12))

        tree_wrap = tk.Frame(left.body, bg=theme.BORDER)
        tree_wrap.pack(fill="both", expand=True)
        tree_inner = tk.Frame(tree_wrap, bg=theme.SURFACE)
        tree_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.fields = ttk.Treeview(
            tree_inner,
            columns=("value",),
            show="tree headings",
            style="Steps.Treeview",
            selectmode="browse",
        )
        self.fields.heading("#0", text="FIELD", anchor="w")
        self.fields.heading("value", text="VALUE", anchor="w")
        self.fields.column("#0", width=185, minwidth=140, stretch=False)
        self.fields.column("value", width=300, minwidth=180, anchor="w", stretch=True)
        fvs = ttk.Scrollbar(tree_inner, orient="vertical", command=self.fields.yview)
        self.fields.configure(yscrollcommand=fvs.set)
        fvs.pack(side="right", fill="y")
        self.fields.pack(fill="both", expand=True)
        self.fields.tag_configure("group", font=self.fonts.small_bold, background=theme.SURFACE_ALT)
        self.fields.tag_configure("fixed", foreground=theme.WARN)

        # Right: Decimal Reconciliation & LLM Corrections
        right = Card(
            frame,
            title="Reconciliation & Corrections",
            subtitle="Exact Decimal math verification",
            fonts=self.fonts,
            pad=16,
        )
        right.grid_in(row=1, column=1, sticky="nsew")
        self.checks = MonoPanel(right.body, self.fonts, wrap="word", height=24)
        self.checks.pack(fill="both", expand=True)
        self.checks.set("Run Stage 2 (Groq Validation) to structure and reconcile the extracted order.")
        return frame

    # -- Screen 3: Fakturama Automation & Evidence ---------------------- #
    def _panel_ui(self, parent) -> tk.Frame:
        frame = tk.Frame(parent, bg=theme.PAGE)
        frame.rowconfigure(1, weight=1)
        frame.columnconfigure(0, weight=58, uniform="ui_cols")
        frame.columnconfigure(1, weight=42, uniform="ui_cols")

        # Run Summary Hero Strip
        hero = tk.Frame(frame, bg=theme.PAGE)
        hero.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        self.run_sum_status = SummaryTile(hero, "Run Status", self.fonts)
        self.run_sum_steps = SummaryTile(hero, "Steps Passed", self.fonts)
        self.run_sum_docs = SummaryTile(hero, "Documents", self.fonts)
        self.run_sum_tiers = SummaryTile(hero, "UI Grounding", self.fonts)
        for i, tile in enumerate(
            (self.run_sum_status, self.run_sum_steps, self.run_sum_docs, self.run_sum_tiers)
        ):
            tile.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
            hero.columnconfigure(i, weight=1)

        # Left: Steps Table
        left = Card(
            frame,
            title="Automation Steps",
            subtitle="Every action carries its spec reference and duration",
            fonts=self.fonts,
            pad=16,
        )
        left.grid_in(row=1, column=0, sticky="nsew", padx=(0, 12))

        RoundedButton(
            left.header_actions,
            text="Load report…",
            command=self.load_report_dialog,
            variant="ghost",
            fonts=self.fonts,
            height=30,
            radius=7,
            width=108,
            parent_bg=theme.SURFACE,
            font=self.fonts.small_bold,
        ).pack(side="right")

        step_wrap = tk.Frame(left.body, bg=theme.BORDER)
        step_wrap.pack(fill="both", expand=True)
        step_inner = tk.Frame(step_wrap, bg=theme.SURFACE)
        step_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.steps = ttk.Treeview(
            step_inner,
            columns=("spec", "step", "status", "s"),
            show="headings",
            style="Steps.Treeview",
            selectmode="browse",
        )
        for col, text, width, anchor, stretch in (
            ("spec", "SPEC", 56, "w", False),
            ("step", "STEP", 240, "w", True),
            ("status", "STATUS", 92, "w", False),
            ("s", "SEC", 48, "e", False),
        ):
            self.steps.heading(col, text=text, anchor=anchor)
            self.steps.column(col, width=width, minwidth=44, anchor=anchor, stretch=stretch)
        svs = ttk.Scrollbar(step_inner, orient="vertical", command=self.steps.yview)
        self.steps.configure(yscrollcommand=svs.set)
        svs.pack(side="right", fill="y")
        self.steps.pack(fill="both", expand=True)
        self.steps.bind("<<TreeviewSelect>>", self._on_step_selected)

        for status, (fg, _bg) in theme.STATUS_COLOURS.items():
            self.steps.tag_configure(status, foreground=fg)
        self.steps.tag_configure(
            "stage",
            font=self.fonts.small_bold,
            background=theme.SURFACE_ALT,
            foreground=theme.TEXT,
        )

        # Right: Evidence / Final Results / Live Log Card
        right = Card(
            frame,
            title="Execution Inspector",
            subtitle="Step screenshots, real DB verification results, and live logs",
            fonts=self.fonts,
            pad=16,
        )
        right.grid_in(row=1, column=1, sticky="nsew")

        self.open_button = RoundedButton(
            right.header_actions,
            text="Open folder",
            command=self.open_run_dir,
            variant="ghost",
            fonts=self.fonts,
            height=30,
            radius=7,
            width=102,
            parent_bg=theme.SURFACE,
            font=self.fonts.small_bold,
        )
        self.open_button.pack(side="right")
        self.open_button.state(["disabled"])

        self.right_tabs = SegmentedControl(
            right.body,
            items=[(1, "Evidence"), (2, "Final Results"), (3, "Live Log")],
            fonts=self.fonts,
            on_select=self._switch_right_tab,
        )
        self.right_tabs.pack(anchor="w", pady=(0, 10))

        self._right_host = tk.Frame(right.body, bg=theme.SURFACE)
        self._right_host.pack(fill="both", expand=True)
        self._right_host.rowconfigure(0, weight=1)
        self._right_host.columnconfigure(0, weight=1)

        # Tab 1: Step Screenshot Evidence + Step Details
        tab_ev = tk.Frame(self._right_host, bg=theme.SURFACE)
        shot_wrap = tk.Frame(tab_ev, bg=theme.BORDER)
        shot_wrap.pack(fill="both", expand=True)
        shot_inner = tk.Frame(shot_wrap, bg=theme.SURFACE_ALT, padx=6, pady=6)
        shot_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.shot_label = tk.Label(
            shot_inner,
            bg=theme.SURFACE_ALT,
            fg=theme.MUTED,
            text="Select a completed step to view its screenshot\n(click screenshot to enlarge)",
            font=self.fonts.small,
            cursor="hand2",
            justify="center",
        )
        self.shot_label.pack(fill="both", expand=True)
        self.shot_label.bind("<Button-1>", lambda _e: self._inspect_step_shot())

        self.step_detail = MonoPanel(tab_ev, self.fonts, wrap="word", height=7)
        self.step_detail.pack(fill="x", pady=(10, 0))

        # Tab 2: Structured Final Results + DB Verification
        tab_res = tk.Frame(self._right_host, bg=theme.SURFACE)
        self.results_panel = MonoPanel(tab_res, self.fonts, wrap="word", height=22)
        self.results_panel.pack(fill="both", expand=True)
        self.results_panel.set(
            "Run the pipeline or load a saved report to inspect Customer, Products, Order, "
            "Invoice, Totals, Payment Status, and Database Verification results."
        )

        # Tab 3: Live Execution Log Stream
        tab_log = tk.Frame(self._right_host, bg=theme.SURFACE)
        self.log_panel = MonoPanel(tab_log, self.fonts, wrap="word", height=22)
        self.log_panel.pack(fill="both", expand=True)
        self.log_panel.set("Execution logs will stream live here while a stage is running.\n")

        self._right_panels = {1: tab_ev, 2: tab_res, 3: tab_log}
        self._switch_right_tab(1)
        return frame

    def _switch_right_tab(self, tab_id: int) -> None:
        self._right_tab = tab_id
        for k, panel in self._right_panels.items():
            panel.grid_forget()
        self._right_panels[tab_id].grid(row=0, column=0, sticky="nsew")
        self.right_tabs.set_active(tab_id)

    # ------------------------------------------------------------------ #
    # navigation / small UI helpers
    # ------------------------------------------------------------------ #
    def show_panel(self, number: int) -> None:
        self._active_panel = number
        for n, panel in self.panels.items():
            panel.grid_forget()
            self.stage_items[n].set_active(n == number)
        self.panels[number].grid(row=0, column=0, sticky="nsew")
        self.segmented.set_active(number)
        title, sub = PANEL_META.get(number, ("", ""))
        self.view_title.configure(text=title)
        self.view_sub.configure(text=sub)

    def say(self, message: str, status: Optional[str] = None) -> None:
        self.status.configure(text=message)
        if status:
            fg, _ = theme.status_colours(status)
            self._set_status_dot(fg)

    def _copy_ocr(self) -> None:
        txt = self.ocr_panel.get_text().strip()
        if not txt:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(txt)
        self.btn_copy_ocr.set_text("Copied ✓")
        self.root.after(1400, lambda: self.btn_copy_ocr.set_text("Copy text"))

    def _inspect_source_image(self) -> None:
        if self.image_path and self.image_path.exists():
            open_image_lightbox(self.root, self.image_path, "Source Order Image", self.fonts)

    def _inspect_step_shot(self) -> None:
        if self._current_shot_path and self._current_shot_path.exists():
            open_image_lightbox(self.root, self._current_shot_path, "Step Evidence", self.fonts)

    def _set_progress(self, fraction: float) -> None:
        frac = max(0.0, min(1.0, float(fraction)))
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set_value(frac)
        self.pct_label.configure(text="%d%%" % round(frac * 100))

    def _poll_fakturama_status(self) -> None:
        """Refresh the Fakturama connection chip without blocking the UI."""
        title = _detect_fakturama_window()
        if title:
            self.fkt_chip.set("Fakturama: Connected", "ok")
        else:
            self.fkt_chip.set("Fakturama: Offline", "idle")
        self.root.after(4000, self._poll_fakturama_status)

    def _attach_log_handler(self) -> None:
        if self._log_handler is not None:
            return
        self._log_handler = _QueueLogHandler(self._post)
        logging.getLogger("f2c").addHandler(self._log_handler)

    def _detach_log_handler(self) -> None:
        if self._log_handler is not None:
            logging.getLogger("f2c").removeHandler(self._log_handler)
            self._log_handler = None

    def _busy(self, busy: bool) -> None:
        state = ["disabled"] if busy else ["!disabled"]
        self.run_button.state(state)
        self.btn_ocr.state(state)
        self.btn_choose.state(state)
        if not busy:
            self._detach_log_handler()
            self.btn_stop.state(["disabled"])
            self.btn_stop.set_text("■ Stop")
            self.btn_llm.state(["!disabled"] if self.ocr_layout else ["disabled"])
            self.btn_ui.state(["!disabled"] if self.doc is not None else ["disabled"])
            self.run_button.set_text("▶  Run Full Pipeline")
            self.progress.stop()
            self.progress.configure(mode="determinate")
        else:
            self._attach_log_handler()
            self.btn_stop.state(["!disabled"])
            self.btn_stop.set_text("■ Stop")
            self.btn_llm.state(["disabled"])
            self.btn_ui.state(["disabled"])
            self.run_button.set_text("Running…")
            self.status_chip.set("Running", "running")
            self._set_status_dot(theme.ACCENT)
            self.progress.configure(mode="indeterminate")
            self.progress.start(18)

    def stop_run(self) -> None:
        """Request safe cancellation at the next stage or automation step boundary."""
        if not self.busy():
            return
        self._cancel_event.set()
        self.btn_stop.state(["disabled"])
        self.btn_stop.set_text("Stopping…")
        self.say("Cancellation requested — stopping safely after current operation…", status="warn")
        self._post("log", ("WARNING", "User requested safe stop; halting at next step boundary."))

    # ------------------------------------------------------------------ #
    # image
    # ------------------------------------------------------------------ #
    def choose_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose an order image",
            initialdir=str(DEFAULT_IMAGE.parent if DEFAULT_IMAGE.exists() else REPO_ROOT),
            filetypes=[
                ("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self._set_image(Path(path))

    def _set_image(self, path: Path) -> None:
        self.image_path = path
        self.error_banner.hide()
        self.image_label.configure(
            text="%s  ·  %.0f KB" % (path.name, path.stat().st_size / 1024)
        )
        self._show_thumbnail(path)

        # a new image invalidates everything downstream
        self.ocr_result = None
        self.ocr_layout = ""
        self.ocr_plain = ""
        self.raw = None
        self.doc = None
        self._current_shot_path = None
        self.ocr_panel.set(
            "Loaded %s. Click 'Run Full Pipeline' or '1 · OCR' to begin." % path.name
        )
        self.checks.set("Awaiting Stage 2 (Groq Validation).")
        self.fields.delete(*self.fields.get_children())
        self.steps.delete(*self.steps.get_children())
        self._step_details.clear()
        self.shots.clear()

        # Reset summary cards
        self.m_engine.set("—", theme.TEXT)
        self.m_words.set("—", theme.TEXT)
        self.m_conf.set("—", theme.TEXT)
        self.m_low.set("—", theme.TEXT)
        for tile in (self.sum_ref, self.sum_customer, self.sum_total, self.sum_payment):
            tile.set("—", "awaiting extraction", theme.TEXT)
        for tile in (
            self.run_sum_status,
            self.run_sum_steps,
            self.run_sum_docs,
            self.run_sum_tiers,
        ):
            tile.set("—", "not run yet", theme.TEXT)

        for number, _name, hint in STAGES:
            self.stage_items[number].set_status("idle", hint)
        self.btn_llm.state(["disabled"])
        self.btn_ui.state(["disabled"])
        self.status_chip.set("Ready", "idle")
        self._set_progress(0.0)
        self.results_panel.set(
            "Run the pipeline or load a saved report to inspect Customer, Products, Order, "
            "Invoice, Totals, Payment Status, and Database Verification results."
        )
        self.log_panel.set("Execution logs will stream live here while a stage is running.\n")
        self.show_panel(1)
        self.say("%s loaded. Ready to run." % path.name, status="idle")
        self.root.after(350, lambda: self._show_thumbnail(path))

    def _show_thumbnail(self, path: Path) -> None:
        try:
            self.root.update_idletasks()
            box_w = max(180, self.preview.winfo_width() - 8)
            box_h = max(140, self.preview.winfo_height() - 8)
            self._thumb_img = rounded_thumbnail(
                path, box_w, box_h, radius=8, bg=theme.SIDEBAR_CARD
            )
            self.preview.configure(image=self._thumb_img, text="", width=0, height=0)
        except Exception as exc:
            self.preview.configure(image="", text="Preview unavailable\n%s" % exc)

    # ------------------------------------------------------------------ #
    # running
    # ------------------------------------------------------------------ #
    def _start(self, target, *args) -> bool:
        if self.worker is not None and self.worker.is_alive():
            messagebox.showinfo("Busy", "A stage is already running.")
            return False
        if self.image_path is None:
            messagebox.showwarning("No image", "Choose an order image first.")
            return False
        self._cancel_event.clear()
        self.error_banner.hide()
        self.log_panel.clear()
        self._busy(True)
        self.worker = threading.Thread(target=target, args=args, daemon=True)
        self.worker.start()
        return True

    def run_ocr(self) -> None:
        self._start(self._work_ocr, False)

    def run_llm(self) -> None:
        self._start(self._work_llm, False, self.ocr_layout)

    def run_ui(self) -> None:
        self._start(self._work_ui, self.doc)

    def run_all(self) -> None:
        self._start(self._work_all)

    # -- worker bodies (NO widget access below this line) ---------------- #
    def _post(self, kind: str, payload: Any = None) -> None:
        self.q.put((kind, payload))

    def _work_all(self) -> None:
        layout = self._work_ocr(chain=True)
        if not layout or self._cancel_event.is_set():
            if self._cancel_event.is_set():
                self._post("cancelled", "Stopped after Stage 1 (OCR).")
            self._post("idle", None)
            return
        doc = self._work_llm(chain=True, layout=layout)
        if doc is None or self._cancel_event.is_set():
            if self._cancel_event.is_set():
                self._post("cancelled", "Stopped after Stage 2 (AI Validation).")
            self._post("idle", None)
            return
        self._work_ui(doc=doc)

    def _work_ocr(self, chain: bool = False) -> Optional[str]:
        from ..extract.ocr import low_confidence_words, read_image

        self._post("stage", (1, "running", "reading the image…"))
        self._post("status", "Stage 1 — running EasyOCR over %s" % self.image_path.name)
        self._post("progress", 0.08)
        try:
            result = read_image(self.image_path, engine=SETTINGS.ocr_engine)
            layout = result.layout_text()
            plain = result.plain_text()
            # Persist OCR artifact under out/extraction-cache/
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            key = _file_sha256_prefix(self.image_path)
            (CACHE_DIR / ("%s.ocr.txt" % key)).write_text(layout, encoding="utf-8")
        except Exception as exc:
            self._post("stage", (1, "failed", str(exc)[:60]))
            self._post("error", ("OCR Extraction", exc, traceback.format_exc()))
            return None

        self._post(
            "ocr-done",
            {
                "engine": result.engine,
                "words": len(result.words),
                "confidence": result.mean_confidence(),
                "low": len(low_confidence_words(result)),
                "layout": layout,
                "plain": plain,
                "result": result,
            },
        )
        if not chain:
            self._post("idle", None)
        return layout

    def _work_llm(self, chain: bool = False, layout: Optional[str] = None) -> Any:
        from ..extract import llm, pipeline
        from ..extract.validate import reconcile

        text = layout if layout is not None else self.ocr_layout
        self._post("stage", (2, "running", "%s / %s" % (SETTINGS.provider, SETTINGS.model)))
        self._post("status", "Stage 2 — structuring transcription with %s" % SETTINGS.model)
        self._post("progress", 0.30)
        try:
            if not text or not text.strip():
                raise ValueError("No OCR text available. Run Stage 1 (OCR Extraction) first.")
            raw = llm.structure(text)
            doc = pipeline.normalise(raw)
            problems = reconcile(doc, strict=False)
            # Persist structured extraction JSON artifact
            if self.image_path is not None:
                CACHE_DIR.mkdir(parents=True, exist_ok=True)
                key = _file_sha256_prefix(self.image_path)
                (CACHE_DIR / ("%s.json" % key)).write_text(
                    json.dumps(raw, indent=2, default=str), encoding="utf-8"
                )
        except Exception as exc:
            self._post("stage", (2, "failed", str(exc)[:60]))
            self._post("error", ("Groq Validation", exc, traceback.format_exc()))
            return None

        self._post("llm-done", {"raw": raw, "doc": doc, "problems": problems})
        if problems:
            self._post("stage", (2, "failed", "%d reconciliation problem(s)" % len(problems)))
            if not chain:
                self._post("idle", None)
            return None
        if not chain:
            self._post("idle", None)
        return doc

    def _work_ui(self, doc: Any = None) -> None:
        from ..flow.orchestrator import run_flow
        from ..verify.db import verify_against_database

        target_doc = doc if doc is not None else self.doc
        if target_doc is None:
            self._post(
                "error",
                ("Fakturama Automation", ValueError("No validated OrderDoc available."), ""),
            )
            self._post("idle", None)
            return

        self._post("stage", (3, "running", "driving Fakturama"))
        self._post("status", "Stage 3 — launching/attaching Fakturama & running Stages 0–5")
        self._post("progress", 0.45)

        def _listener(kind: str, payload: Any) -> None:
            self._post(kind, payload)
            if self._cancel_event.is_set() and kind == "step-begin":
                raise _CancelledByUser("Automation cancelled safely by user.")

        try:
            art = run_flow(
                target_doc,
                dry_run=False,
                launch=True,
                verify_db=True,
                listener=_listener,
            )
            report = json.loads((art.dir / "report.json").read_text(encoding="utf-8"))
            if self._cancel_event.is_set() and report.get("status") == "failed":
                report["status"] = "cancelled"
            # Always attach real read-only HSQLDB verification even when halted early
            if "db_verification" not in report:
                try:
                    report["db_verification"] = verify_against_database(target_doc)
                except Exception as db_exc:
                    report["db_verification"] = {
                        "ok": False,
                        "problems": ["database verification unavailable: %s" % db_exc],
                        "summary": "database verification unavailable: %s" % db_exc,
                    }
            self._post("flow-report", report)
        except Exception as exc:
            self._post("stage", (3, "failed", str(exc)[:60]))
            self._post("error", ("Fakturama Automation", exc, traceback.format_exc()))
        self._post("idle", None)

    # ------------------------------------------------------------------ #
    # the only place widgets are touched
    # ------------------------------------------------------------------ #
    def _pump(self) -> None:
        handled = False
        try:
            while True:
                kind, payload = self.q.get_nowait()
                self._handle(kind, payload)
                handled = True
        except queue.Empty:
            pass
        if handled:
            self._write_state()
        self.root.after(60, self._pump)

    def _handle(self, kind: str, payload: Any) -> None:
        if kind == "status":
            self.say(payload)
        elif kind == "progress":
            self._set_progress(payload)
        elif kind == "log":
            self._on_log(*payload)
        elif kind == "cancelled":
            self._on_cancelled(payload)
        elif kind == "stage":
            number, status, hint = payload
            self.stage_items[number].set_status(status, hint)
            if status == "running":
                self.show_panel(number)
        elif kind == "idle":
            self._busy(False)
        elif kind == "error":
            self._on_error(*payload)
        elif kind == "ocr-done":
            self._on_ocr(payload)
        elif kind == "llm-done":
            self._on_llm(payload)
        elif kind == "run-start":
            self._on_run_start(payload)
        elif kind == "step-begin":
            self._on_step(payload, begin=True)
        elif kind == "step-end":
            self._on_step(payload, begin=False)
        elif kind == "run-end":
            self._on_run_end(payload)
        elif kind == "flow-report":
            self._on_flow_report(payload)

    def _on_log(self, level: str, line: str) -> None:
        tag = None
        if level in ("ERROR", "CRITICAL"):
            tag = "err"
        elif level == "WARNING":
            tag = "warn"
        self.log_panel.append(line + "\n", tag)

    def _on_cancelled(self, message: str) -> None:
        self.status_chip.set("Cancelled", "warn")
        self.say(message, status="warn")

    # -- stage 1 --------------------------------------------------------- #
    def _on_ocr(self, data: Dict[str, Any]) -> None:
        self.ocr_result = data["result"]
        self.ocr_layout = data["layout"]
        self.ocr_plain = data["plain"]

        conf = data["confidence"]
        self.m_engine.set(data["engine"], theme.TEXT)
        self.m_words.set(str(data["words"]), theme.TEXT)
        self.m_conf.set("%.0f%%" % (conf * 100), theme.OK if conf >= 0.8 else theme.WARN, sub="mean %.2f" % conf)
        self.m_low.set(str(data["low"]), theme.OK if data["low"] == 0 else theme.WARN)

        self.ocr_panel.set(data["layout"])
        self.stage_items[1].set_status(
            "ok", "%d words · %.0f%% conf" % (data["words"], conf * 100)
        )
        self.btn_llm.state(["!disabled"])
        self.status_chip.set("OCR Done", "ok")
        self._set_progress(0.25)
        self.say(
            "Stage 1 complete — %d words read by %s (%.2f mean confidence)."
            % (data["words"], data["engine"], conf),
            status="ok",
        )

    # -- stage 2 --------------------------------------------------------- #
    def _on_llm(self, data: Dict[str, Any]) -> None:
        doc = data["doc"]
        self.doc = doc
        self.raw = data["raw"]
        problems: List[str] = data["problems"]

        corrections = self._corrections(doc)
        self._fill_order_hero(doc)
        self._fill_fields(doc, corrections)
        self._fill_checks(doc, problems, corrections)

        if problems:
            self.stage_items[2].set_status("failed", "%d problem(s)" % len(problems))
            self.status_chip.set("Check Failed", "failed")
            self.say("Stage 2 — extraction does not reconcile; UI run is blocked.", status="failed")
            self.btn_ui.state(["disabled"])
        else:
            hint = (
                "reconciled · %d fix(es)" % len(corrections) if corrections else "reconciled ✓"
            )
            self.stage_items[2].set_status("ok", hint)
            self.status_chip.set("Reconciled", "ok")
            self._set_progress(0.45)
            self.btn_ui.state(["!disabled"])
            self.say("Stage 2 complete — all totals reconcile. Ready for Fakturama.", status="ok")

    def _fill_order_hero(self, doc) -> None:
        self.sum_ref.set(doc.external_ref or "—", "Date %s" % doc.order_date, theme.TEXT)
        self.sum_customer.set(doc.company or "—", doc.contact_name or doc.alias or "", theme.TEXT)
        self.sum_total.set(
            "%s %s" % (doc.currency, doc.gross_total),
            "Net %s · VAT %s" % (doc.net_total, doc.vat_total),
            theme.ACCENT_DARK,
        )
        pay_color = theme.OK if doc.is_paid else theme.WARN
        pay_sub = "%s · %s" % (doc.payment_method, doc.payment_date or "unpaid")
        self.sum_payment.set(doc.paid_status, pay_sub, pay_color)

    def _corrections(self, doc) -> Dict[str, str]:
        """Fields whose final value is not literally in the OCR reading."""
        hay = _norm(getattr(self, "ocr_plain", "") + self.ocr_layout)
        out: Dict[str, str] = {}
        candidates = [
            ("external_ref", doc.external_ref),
            ("company", doc.company),
            ("contact", doc.contact_name),
            ("alias", doc.alias),
            ("email", doc.email),
            ("phone", doc.phone),
            ("billing.street", doc.billing.street),
            ("billing.zip", doc.billing.zip),
            ("delivery.street", doc.delivery.street),
            ("delivery.zip", doc.delivery.zip),
            ("payment_method", doc.payment_method),
            ("net_total", doc.net_total),
            ("vat_total", doc.vat_total),
            ("gross_total", doc.gross_total),
        ]
        for item in doc.items:
            candidates += [
                ("item %s sku" % item.sku, item.sku),
                ("item %s description" % item.sku, item.description),
                ("item %s qty" % item.sku, item.qty),
                ("item %s unit net" % item.sku, item.unit_net),
            ]
        for label, value in candidates:
            if value in (None, "") or _norm(value) in hay:
                continue
            out[label] = str(value)
        return out

    def _fill_fields(self, doc, corrections: Dict[str, str]) -> None:
        self.fields.delete(*self.fields.get_children())

        def group(name: str) -> str:
            return self.fields.insert("", "end", text=name, open=True, tags=("group",))

        def row(parent: str, label: str, value: Any, key: str = "") -> None:
            fixed = (key or label) in corrections
            self.fields.insert(
                parent,
                "end",
                text="   " + label,
                values=(("%s   ● corrected" % value) if fixed else value,),
                tags=("fixed",) if fixed else (),
            )

        g = group("Order")
        row(g, "Date", doc.order_date)
        row(g, "Cust.Ref.", doc.external_ref, "external_ref")
        row(g, "Currency", doc.currency)

        g = group("Debtor")
        row(g, "Company", doc.company, "company")
        row(g, "Contact", doc.contact_name, "contact")
        row(g, "Alias", doc.alias, "alias")
        row(g, "E-mail", doc.email, "email")
        row(g, "Telephone", doc.phone, "phone")

        g = group("Addresses")
        row(
            g,
            "Billing",
            "%s, %s %s, %s"
            % (doc.billing.street, doc.billing.zip, doc.billing.city, doc.billing.country),
        )
        row(
            g,
            "Delivery",
            "%s, %s %s, %s%s"
            % (
                doc.delivery.street,
                doc.delivery.zip,
                doc.delivery.city,
                doc.delivery.country,
                "  (same as billing)" if doc.delivery_same_as_billing else "",
            ),
        )

        g = group("Payment")
        row(g, "Method", doc.payment_method, "payment_method")
        row(g, "Fakturama code", doc.payment_code)
        row(g, "Paid status", doc.paid_status)
        row(g, "Payment date", doc.payment_date or "—")

        g = group("Items")
        for i, it in enumerate(doc.items, 1):
            node = self.fields.insert(
                g,
                "end",
                text="   %d. %s" % (i, it.sku),
                open=True,
                values=(
                    "%s  ×%s @ %s  −%s%%  VAT %s%%  = %s"
                    % (
                        it.description,
                        it.qty,
                        it.unit_net,
                        it.discount_pct,
                        it.vat_pct,
                        it.computed_line_net,
                    ),
                ),
            )
            self.fields.insert(
                node,
                "end",
                text="      product gross (3.9)",
                values=(
                    "%s × (1 + %s/100) = %s"
                    % (it.unit_net, it.vat_pct, it.product_gross_price),
                ),
            )
            self.fields.insert(
                node,
                "end",
                text="      VAT record (3.4)",
                values=(it.vat_name,),
            )

        g = group("Totals")
        row(g, "Total Net", doc.net_total, "net_total")
        row(g, "VAT", doc.vat_total, "vat_total")
        row(g, "Total", doc.gross_total, "gross_total")

    def _fill_checks(self, doc, problems: List[str], corrections: Dict[str, str]) -> None:
        from ..models import money

        self.checks.clear()
        p = self.checks

        p.append("RECONCILIATION\n", "head")
        p.append("Recomputed from extracted values using exact Decimal arithmetic.\n\n", "dim")

        for it in doc.items:
            ok = money(it.computed_line_net) == money(it.line_net)
            p.append("  %s  " % ("✓" if ok else "✗"), "ok" if ok else "err")
            p.append(
                "line %s: %s × %s × (1 − %s/100) = %s   (image: %s)\n"
                % (
                    it.sku,
                    it.qty,
                    it.unit_net,
                    it.discount_pct,
                    it.computed_line_net,
                    money(it.line_net),
                )
            )

        net = money(sum((i.computed_line_net for i in doc.items), Decimal(0)))
        vat = money(
            sum(
                (i.computed_line_net * i.vat_pct / Decimal(100) for i in doc.items),
                Decimal(0),
            )
        )
        for label, computed, stated in (
            ("net total", net, money(doc.net_total)),
            ("VAT total", vat, money(doc.vat_total)),
            ("gross total", money(net + vat), money(doc.gross_total)),
        ):
            ok = abs(computed - stated) <= Decimal("0.01")
            p.append("  %s  " % ("✓" if ok else "✗"), "ok" if ok else "err")
            p.append("%s: computed %s   (image: %s)\n" % (label, computed, stated))

        paid_ok = (doc.is_paid and doc.payment_date is not None) or (
            not doc.is_paid and doc.payment_date is None
        )
        p.append("  %s  " % ("✓" if paid_ok else "✗"), "ok" if paid_ok else "err")
        p.append("paid status %s matches payment date\n" % doc.paid_status)

        code_ok = bool(doc.payment_code)
        p.append("  %s  " % ("✓" if code_ok else "✗"), "ok" if code_ok else "err")
        p.append("payment %r → %r (spec 2.10.4)\n" % (doc.payment_method, doc.payment_code))

        p.append("\nMODEL CORRECTIONS\n", "head")
        if corrections:
            p.append("Values repaired by Groq compared to raw OCR:\n\n", "dim")
            for label, value in corrections.items():
                p.append("  ● ", "warn")
                p.append("%-20s %s\n" % (label, value))
        else:
            p.append("  ✓ ", "ok")
            p.append("Every extracted value appears literally in the OCR reading.\n")

        p.append("\nVERDICT\n", "head")
        if problems:
            for prob in problems:
                p.append("  ✗ ", "err")
                p.append("%s\n" % prob)
            p.append("\nRun blocked until reconciliation passes.\n", "err")
        else:
            p.append("  ✓ ", "ok")
            p.append("Extraction reconciles exactly. Ready to drive Fakturama.\n")
        p.scroll_top()

    # -- stage 3 --------------------------------------------------------- #
    def _on_run_start(self, payload: Dict[str, Any]) -> None:
        self.run_dir = Path(payload["dir"])
        self.shots.clear()
        self._step_details.clear()
        self._current_stage = None
        self.steps.delete(*self.steps.get_children())
        self.open_button.state(["!disabled"])
        self.run_sum_status.set("Running", self.run_dir.name, theme.ACCENT_DARK)
        self.run_sum_steps.set("0", "in progress", theme.TEXT)
        self._stage_header("Stage 0 — launch")
        self.say("Run folder: %s" % self.run_dir, status="running")

    _STAGE_TITLES = {
        "0": "Stage 0 — launch and prerequisites",
        "1": "Stage 1 — order header (spec 1.x)",
        "2": "Stage 2 — debtor (spec 2.x)",
        "3": "Stage 3 — products and item lines (spec 3.x)",
        "4": "Stage 4 — complete and save the order (spec 4.x)",
        "5": "Stage 5 — linked invoice (spec 5.x)",
    }

    def _stage_header(self, text: str) -> None:
        self.steps.insert("", "end", values=("", text, "", ""), tags=("stage",))

    def _on_step(self, rec: Dict[str, Any], begin: bool) -> None:
        iid = "step-%d" % rec["index"]
        spec = str(rec["spec"])
        stage = spec.split(".")[0]

        if begin:
            if stage != getattr(self, "_current_stage", None) and stage in self._STAGE_TITLES:
                self._current_stage = stage
                self._stage_header(self._STAGE_TITLES[stage])
            self.steps.insert(
                "",
                "end",
                iid=iid,
                values=(spec, rec["title"], "running…", ""),
                tags=("running",),
            )
            self.steps.see(iid)
            self.say("[%s] %s" % (spec, rec["title"]), status="running")
            return

        if not self.steps.exists(iid):
            return
        status = rec["status"]
        label = status
        if rec.get("attempts", 1) > 1:
            label = "%s (%d×)" % (status, rec["attempts"])
        self.steps.item(
            iid,
            values=(spec, rec["title"], label, "%.1f" % rec["seconds"]),
            tags=(status,),
        )
        if rec.get("screenshot") and self.run_dir is not None:
            self.shots[iid] = str(self.run_dir / "screenshots" / rec["screenshot"])
        self.steps.set(iid, "step", rec["title"])
        self._step_details[iid] = rec
        self.steps.see(iid)

        ok_count = sum(1 for r in self._step_details.values() if r.get("status") == "ok")
        fail_count = sum(
            1 for r in self._step_details.values() if r.get("status") in ("failed", "manual-review")
        )
        sub_txt = "%d failed" % fail_count if fail_count else "completed steps"
        self.run_sum_steps.set(
            "%d / %d" % (ok_count, len(self._step_details)),
            sub_txt,
            theme.ERR if fail_count else (theme.OK if status == "ok" else theme.TEXT),
        )
        # Advance progress smoothly across ~68 typical automation steps (45% -> 95%)
        step_frac = 0.45 + min(0.50, (len(self._step_details) / 68.0) * 0.50)
        self._set_progress(step_frac)
        if spec == "0.1" and status == "ok":
            self._poll_fakturama_status()

    def _on_step_selected(self, _event=None) -> None:
        sel = self.steps.selection()
        if not sel:
            return
        iid = sel[0]
        rec = self._step_details.get(iid)
        self.step_detail.clear()
        if rec:
            self.step_detail.append("[%s] %s\n" % (rec["spec"], rec["title"]), "head")
            self.step_detail.append(
                "%s in %.2fs · %d attempt(s)\n\n"
                % (rec["status"], rec["seconds"], rec.get("attempts", 1)),
                "dim",
            )
            if rec.get("detail"):
                self.step_detail.append("%s\n" % rec["detail"])
            for note in rec.get("recovered", []):
                self.step_detail.append("\n↺ %s\n" % note, "warn")
        self.step_detail.scroll_top()
        self._show_shot(self.shots.get(iid))
        self._switch_right_tab(1)

    def _show_shot(self, path: Optional[str]) -> None:
        if not path or not Path(path).exists():
            self._current_shot_path = None
            self.shot_label.configure(
                image="", text="No screenshot recorded for this step"
            )
            self._preview_img = None
            return
        try:
            self._current_shot_path = Path(path)
            self.root.update_idletasks()
            w = max(260, self.shot_label.winfo_width() - 10)
            h = max(200, self.shot_label.winfo_height() - 10)
            self._preview_img = rounded_thumbnail(
                Path(path), w, h, radius=6, bg=theme.SURFACE_ALT
            )
            self.shot_label.configure(image=self._preview_img, text="")
        except Exception as exc:
            self.shot_label.configure(image="", text="Could not load screenshot:\n%s" % exc)

    def _on_run_end(self, payload: Dict[str, Any]) -> None:
        status = payload["status"]
        if self._cancel_event.is_set() and status == "failed":
            status = "cancelled"
        is_ok = status == "ok"
        chip_text = {
            "ok": "Completed",
            "manual-review": "Manual Review",
            "failed": "Failed",
            "cancelled": "Cancelled",
            "stopped-early": "Stopped Early",
        }.get(status, status.title())
        chip_status = "ok" if is_ok else ("warn" if status in ("manual-review", "cancelled", "stopped-early") else "failed")
        self.stage_items[3].set_status(chip_status, "run %s" % status)
        self.status_chip.set(chip_text, chip_status)
        self._set_progress(1.0 if is_ok else 0.90)
        self.say("Run finished: %s  ·  %s" % (status, payload["dir"]), status=chip_status)

    def _find_traceback_text(self) -> str:
        if self.run_dir is None or not self.run_dir.exists():
            return ""
        files = sorted(self.run_dir.glob("*traceback*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            return ""
        try:
            return files[0].read_text(encoding="utf-8", errors="replace")[-2500:]
        except Exception:
            return ""

    def _on_flow_report(self, report: Dict[str, Any]) -> None:
        self._last_report = report
        steps = report.get("steps", [])
        done = sum(1 for s in steps if s["status"] == "ok")
        failed_steps = [s for s in steps if s["status"] in ("failed", "manual-review")]
        tiers = report.get("grounding_tier_usage", {})
        status = report.get("status", "?")
        state = report.get("flow_state", {})
        dbv = report.get("db_verification") or {}

        # Never report "Completed" if automation failed OR DB verification failed
        db_ok = dbv.get("ok") if dbv else None
        if status == "ok" and db_ok is False:
            self.stage_items[3].set_status("failed", "DB verification failed")
            self.status_chip.set("DB Verify Failed", "failed")
        elif status != "ok":
            chip_text = {
                "manual-review": "Manual Review",
                "failed": "Failed",
                "cancelled": "Cancelled",
                "stopped-early": "Stopped Early",
            }.get(status, status.title())
            chip_status = "warn" if status in ("manual-review", "cancelled", "stopped-early") else "failed"
            self.stage_items[3].set_status(chip_status, "run %s" % status)
            self.status_chip.set(chip_text, chip_status)

        st_color = (
            theme.OK
            if (status == "ok" and db_ok is not False)
            else (theme.WARN if status in ("manual-review", "cancelled") else theme.ERR)
        )
        self.run_sum_status.set(status.upper(), self.run_dir.name if self.run_dir else "", st_color)
        step_sub = "%d failed" % len(failed_steps) if failed_steps else "steps ok"
        self.run_sum_steps.set("%d / %d" % (done, len(steps)), step_sub, st_color)
        self.run_sum_docs.set(
            "%s / %s" % (state.get("order_number") or "—", state.get("invoice_number") or "—"),
            "Order / Invoice",
            theme.TEXT,
        )
        tier_text = ", ".join("%s %d" % (k, v) for k, v in tiers.items()) or "—"
        self.run_sum_tiers.set(tier_text, "locator hits", theme.TEXT)

        self._fill_final_results(report)
        self._switch_right_tab(2)

        # Surface exact failed step + error message + traceback in ErrorBanner
        if failed_steps and status != "cancelled":
            last_fail = failed_steps[-1]
            spec = last_fail.get("spec", "?")
            title = last_fail.get("title", "Unknown step")
            detail = last_fail.get("detail") or ("Step ended with status: %s" % last_fail.get("status"))
            tb = self._find_traceback_text()
            self.error_banner.show(
                "Step [%s] %s" % (spec, title),
                detail,
                tb or ("Run folder: %s" % (self.run_dir or "")),
                before=self.panel_host,
            )
        elif status == "ok" and db_ok is False:
            probs = "; ".join(dbv.get("problems", [])) or dbv.get("summary", "Database mismatch")
            self.error_banner.show(
                "Database Verification",
                probs,
                json.dumps(dbv, indent=2, default=str)[:2500],
                before=self.panel_host,
            )

    def _fill_final_results(self, report: Dict[str, Any]) -> None:
        p = self.results_panel
        p.clear()

        status = report.get("status", "?")
        state = report.get("flow_state") or {}
        src = report.get("source") or {}
        dbv = report.get("db_verification") or {}
        found = dbv.get("found") or {}
        steps = report.get("steps", [])
        done = sum(1 for s in steps if s.get("status") == "ok")
        failed = [s for s in steps if s.get("status") in ("failed", "manual-review")]

        p.append("FINAL EXECUTION SUMMARY\n", "head")
        p.append("Run folder:  %s\n" % (self.run_dir or "—"), "dim")
        p.append("Run status:  ")
        p.append(
            "%s\n" % status.upper(),
            "ok" if (status == "ok" and dbv.get("ok") is not False) else ("warn" if status in ("manual-review", "cancelled") else "err"),
        )
        p.append("Steps:       %d passed / %d failed / %d total\n" % (done, len(failed), len(steps)))

        if failed:
            lf = failed[-1]
            p.append("Stopped at:  [%s] %s\n" % (lf.get("spec", "?"), lf.get("title", "")), "err")
            if lf.get("detail"):
                p.append("Detail:      %s\n" % lf["detail"], "err")

        p.append("\nENTITIES & DOCUMENTS\n", "head")
        # Customer
        company = src.get("company") or (self.doc.company if self.doc else "—")
        contact = src.get("contact_name") or (self.doc.contact_name if self.doc else "")
        cust_action = "created" if state.get("debtor_created") else ("reused / found" if found.get("contacts") else "not confirmed")
        p.append("Customer:    %s%s  (%s)\n" % (company, (" / %s" % contact) if contact else "", cust_action))

        # Products
        items = src.get("items") or []
        created_skus = state.get("products_created") or []
        db_prods = found.get("products") or []
        p.append(
            "Products:    %d total (%d created, %d persisted in DB)\n"
            % (len(items), len(created_skus), sum(1 for pr in db_prods if pr.get("rows")))
        )
        if created_skus:
            p.append("             SKUs created: %s\n" % ", ".join(created_skus), "dim")

        # Order & Invoice
        ord_num = state.get("order_number") or "—"
        ord_saved = "saved" if state.get("order_saved") else "not saved"
        inv_num = state.get("invoice_number") or "—"
        inv_saved = "saved" if state.get("invoice_saved") else "not created"
        p.append("Order:       %s  (%s)\n" % (ord_num, ord_saved), "ok" if state.get("order_saved") else "warn")
        p.append("Invoice:     %s  (%s)\n" % (inv_num, inv_saved), "ok" if state.get("invoice_saved") else "err")

        # Financials & Payment
        p.append("\nFINANCIALS & PAYMENT\n", "head")
        cur = src.get("currency") or (self.doc.currency if self.doc else "")
        p.append("Net total:   %s %s\n" % (cur, src.get("net_total", "—")))
        p.append("VAT total:   %s %s\n" % (cur, src.get("vat_total", "—")))
        p.append("Gross total: %s %s\n" % (cur, src.get("gross_total", "—")))
        pay_status = src.get("paid_status") or (self.doc.paid_status if self.doc else "—")
        pay_date = src.get("payment_date") or (self.doc.payment_date if self.doc else "—")
        pay_method = src.get("payment_method") or (self.doc.payment_method if self.doc else "—")
        p.append("Payment:     %s  ·  %s  (date: %s)\n" % (pay_method, pay_status, pay_date or "—"))

        # Database Verification
        p.append("\nDATABASE VERIFICATION (HSQLDB)\n", "head")
        if dbv:
            db_ok = bool(dbv.get("ok"))
            p.append("Result:      ")
            p.append("PASSED ✓\n" if db_ok else "FAILED ✗\n", "ok" if db_ok else "err")
            if dbv.get("summary"):
                p.append("Summary:     %s\n" % dbv["summary"], "ok" if db_ok else "err")
            for prob in dbv.get("problems") or []:
                p.append("  ✗ %s\n" % prob, "err")
            docs_found = found.get("documents") or []
            if docs_found:
                p.append("\nPersisted documents in HSQLDB:\n", "dim")
                for drow in docs_found:
                    p.append(
                        "  · %s %s  |  Cust.Ref. %s  |  Total %s  |  PAID=%s\n"
                        % (
                            drow.get("dtype", "?"),
                            drow.get("name", "?"),
                            drow.get("customerref", "?"),
                            drow.get("total", "?"),
                            drow.get("paid", "?"),
                        )
                    )
        else:
            p.append("No database verification result recorded in this report.\n", "dim")
        p.scroll_top()

    def load_report_dialog(self) -> None:
        initial = REPO_ROOT / "out"
        path = filedialog.askopenfilename(
            title="Open a saved run report",
            initialdir=str(initial if initial.exists() else REPO_ROOT),
            filetypes=[("Run report", "report.json"), ("JSON files", "*.json")],
        )
        if path:
            self.load_report(Path(path))

    def load_report(self, report_path: Path) -> None:
        """Show a finished run's step list and evidence without repeating the run."""
        report_path = Path(report_path)
        if report_path.is_dir():
            report_path = report_path / "report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))

        self._on_run_start({"dir": str(report_path.parent)})
        for step in report.get("steps", []):
            self._on_step(step, begin=True)
            self._on_step(step, begin=False)
        self._on_run_end(
            {"status": report.get("status", "?"), "dir": str(report_path.parent)}
        )
        self._on_flow_report(report)

        source = report.get("source") or {}
        if source:
            try:
                from ..models import OrderDoc

                doc = OrderDoc.model_validate(source)
                self._fill_order_hero(doc)
                self._fill_fields(doc, {})
            except Exception:
                pass

        for number, status, hint in (
            (1, "ok", "from saved run"),
            (2, "ok", "from saved run"),
            (
                3,
                "ok" if report.get("status") == "ok" else report.get("status", "?"),
                "run %s" % report.get("status", "?"),
            ),
        ):
            self.stage_items[number].set_status(status, hint)

        # Auto-select the last step that has a screenshot so evidence shows immediately
        for iid in reversed(list(self.shots.keys())):
            if self.steps.exists(iid):
                self.steps.selection_set(iid)
                self.steps.see(iid)
                self._on_step_selected()
                break

        self.show_panel(3)
        msg = "Loaded %s  ·  %s" % (report_path.parent.name, report.get("status", "?"))
        if source.get("external_ref"):
            msg += "  ·  Cust.Ref. %s" % source["external_ref"]
        self.say(msg, status="ok" if report.get("status") == "ok" else "failed")

    def select_step(self, spec: str) -> None:
        """Select the first step with this spec reference. Used by the demo capture."""
        for iid, rec in self._step_details.items():
            if str(rec.get("spec")) == spec:
                self.steps.selection_set(iid)
                self.steps.see(iid)
                self._on_step_selected()
                return

    def open_run_dir(self) -> None:
        if self.run_dir is None:
            return
        try:
            if sys.platform.startswith("win"):
                subprocess.Popen(["explorer", str(self.run_dir)])
            else:  # pragma: no cover
                subprocess.Popen(["xdg-open", str(self.run_dir)])
        except Exception as exc:
            messagebox.showerror("Could not open", str(exc))

    # ------------------------------------------------------------------ #
    def _on_error(self, stage: str, exc: BaseException, tb: str) -> None:
        self._busy(False)
        self.status_chip.set("Failed", "failed")
        self.say("%s failed: %s" % (stage, exc), status="failed")
        self.error_banner.show(stage, str(exc), tb[-2500:], before=self.panel_host)

    def _state_tick(self) -> None:
        self._write_state()
        self.root.after(1000, self._state_tick)

    def _write_state(self) -> None:
        if self.geometry_file is None:
            return
        path = self.geometry_file.with_name(self.geometry_file.stem + "-state.json")
        try:
            path.write_text(
                json.dumps(
                    {
                        "busy": self.busy(),
                        "ocr_done": bool(self.ocr_layout),
                        "llm_done": self.doc is not None,
                        "run_dir": str(self.run_dir) if self.run_dir else "",
                        "stages": {
                            n: item.badge.cget("text") for n, item in self.stage_items.items()
                        },
                    }
                ),
                encoding="utf-8",
            )
        except Exception:
            pass

    def _write_geometry(self, attempt: int = 1) -> None:
        self.root.update_idletasks()
        if self.run_button.winfo_width() <= 1 and attempt < 40:
            self.root.after(250, lambda: self._write_geometry(attempt + 1))
            return
        widgets = {
            "choose": self.btn_choose,
            "run_all": self.run_button,
            "ocr": self.btn_ocr,
            "llm": self.btn_llm,
            "ui": self.btn_ui,
        }
        out = {"window": self.root.winfo_id()}
        for name, widget in widgets.items():
            if widget is None:
                continue
            out[name] = [
                widget.winfo_rootx(),
                widget.winfo_rooty(),
                widget.winfo_width(),
                widget.winfo_height(),
            ]
        try:
            self.geometry_file.parent.mkdir(parents=True, exist_ok=True)
            self.geometry_file.write_text(json.dumps(out, indent=2), encoding="utf-8")
        except Exception as exc:
            self.say("Could not write geometry file: %s" % exc)

    def busy(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    def run(self) -> None:
        self.root.mainloop()


def main(
    image: Optional[str] = None,
    auto_run: bool = False,
    geometry_file: Optional[str] = None,
    report: Optional[str] = None,
    select: Optional[str] = None,
) -> None:
    from ..logging_setup import setup

    setup()
    app = App(
        Path(image) if image else None,
        auto_run=auto_run,
        geometry_file=Path(geometry_file) if geometry_file else None,
    )
    if report:
        app.root.after(500, lambda: app.load_report(Path(report)))
        if select:
            app.root.after(1200, lambda: app.select_step(select))
    app.run()


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1] if len(sys.argv) > 1 else None)
