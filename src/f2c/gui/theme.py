"""Colours, fonts, DPI setup, and ttk styling for the desktop front end.

A refined two-tone desktop theme: an obsidian navigation rail paired with an
airy light-neutral workspace canvas, hairline borders, and a calm indigo +
emerald semantic accent palette.
"""
from __future__ import annotations

import sys
import tkinter.font as tkfont
from tkinter import ttk

# --------------------------------------------------------------------------- #
# palette
# --------------------------------------------------------------------------- #
# Dark navigation rail
SIDEBAR_BG = "#111318"
SIDEBAR_CARD = "#1A1D26"
SIDEBAR_HOVER = "#232836"
SIDEBAR_ACTIVE = "#262D3F"
SIDEBAR_BORDER = "#272C3A"
SIDEBAR_TEXT = "#F3F4F6"
SIDEBAR_MUTED = "#8E96AA"

# Light workspace canvas
PAGE = "#F4F6FA"
SURFACE = "#FFFFFF"
SURFACE_ALT = "#F8FAFC"
SURFACE_HOVER = "#F1F5F9"
BORDER = "#E5E9F0"
BORDER_STRONG = "#CFD7E3"

# Typography
TEXT = "#111827"
TEXT_SECONDARY = "#4B5563"
MUTED = "#6B7280"

# Brand & accents
ACCENT = "#4F46E5"          # primary indigo
ACCENT_DARK = "#4338CA"     # hover / active indigo
ACCENT_SOFT = "#EEF2FF"     # soft indigo surface
ACCENT_RAIL = "#6366F1"     # lighter indigo for dark rail highlights

# Legacy aliases retained for any external callers
NAVY = "#111827"
NAVY_SOFT = "#1F2937"

# Semantic status colours
OK = "#059669"
OK_BG = "#ECFDF5"
OK_DARK_BG = "#0F2F25"
OK_DARK_FG = "#34D399"

WARN = "#D97706"
WARN_BG = "#FFFBEB"
WARN_DARK_BG = "#33250F"
WARN_DARK_FG = "#FBBF24"

ERR = "#DC2626"
ERR_BG = "#FEF2F2"
ERR_DARK_BG = "#351619"
ERR_DARK_FG = "#F87171"

IDLE = "#6B7280"
IDLE_BG = "#F3F4F6"
IDLE_DARK_BG = "#232836"
IDLE_DARK_FG = "#9CA3AF"

RUNNING_FG = "#4338CA"
RUNNING_BG = "#EEF2FF"
RUNNING_DARK_BG = "#1E2247"
RUNNING_DARK_FG = "#818CF8"

#: status -> (foreground, background) for light surfaces.
STATUS_COLOURS = {
    "idle": (IDLE, IDLE_BG),
    "running": (RUNNING_FG, RUNNING_BG),
    "ok": (OK, OK_BG),
    "skipped": (MUTED, IDLE_BG),
    "manual-review": (WARN, WARN_BG),
    "failed": (ERR, ERR_BG),
}

#: status -> (foreground, background) for dark sidebar badges.
RAIL_STATUS_COLOURS = {
    "idle": (IDLE_DARK_FG, IDLE_DARK_BG),
    "running": (RUNNING_DARK_FG, RUNNING_DARK_BG),
    "ok": (OK_DARK_FG, OK_DARK_BG),
    "skipped": (IDLE_DARK_FG, IDLE_DARK_BG),
    "manual-review": (WARN_DARK_FG, WARN_DARK_BG),
    "failed": (ERR_DARK_FG, ERR_DARK_BG),
}


def status_colours(status: str):
    return STATUS_COLOURS.get(status, STATUS_COLOURS["idle"])


def rail_status_colours(status: str):
    return RAIL_STATUS_COLOURS.get(status, RAIL_STATUS_COLOURS["idle"])


def enable_dpi_awareness() -> None:
    """Opt into sharp per-monitor DPI rendering on Windows."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


# --------------------------------------------------------------------------- #
# fonts
# --------------------------------------------------------------------------- #
class Fonts:
    """Resolved at runtime so the UI uses crisp native system typography."""

    def __init__(self, root):
        families = set(tkfont.families(root))

        def pick(*names, default="TkDefaultFont"):
            for n in names:
                if n in families:
                    return n
            return default

        ui = pick("Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", "Arial")
        ui_display = pick("Segoe UI Variable Display", "Segoe UI", "Inter", ui)
        mono = pick("Cascadia Mono", "JetBrains Mono", "Consolas", "Courier New")

        self.family = ui
        self.display_family = ui_display
        self.mono_family = mono

        self.brand = (ui_display, 14, "bold")
        self.title = (ui_display, 15, "bold")
        self.subtitle = (ui, 9)
        self.h1 = (ui_display, 12, "bold")
        self.h2 = (ui, 10, "bold")
        self.body = (ui, 10)
        self.body_bold = (ui, 10, "bold")
        self.small = (ui, 9)
        self.small_bold = (ui, 9, "bold")
        self.tiny = (ui, 8)
        self.micro = (ui, 8, "bold")
        self.button = (ui, 10, "bold")
        self.button_sm = (ui, 9, "bold")
        self.mono = (mono, 9)
        self.mono_small = (mono, 8)
        self.number = (ui_display, 19, "bold")
        self.hero_value = (ui_display, 13, "bold")


# --------------------------------------------------------------------------- #
def apply(root) -> Fonts:
    """Style the ttk widgets and return the resolved fonts."""
    fonts = Fonts(root)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:  # pragma: no cover
        pass

    root.configure(bg=PAGE)

    style.configure("TFrame", background=PAGE)
    style.configure("Card.TFrame", background=SURFACE)
    style.configure("Inset.TFrame", background=SURFACE_ALT)
    style.configure("Header.TFrame", background=SURFACE)
    style.configure("Rail.TFrame", background=SIDEBAR_BG)

    style.configure("TLabel", background=PAGE, foreground=TEXT, font=fonts.body)
    style.configure("Card.TLabel", background=SURFACE, foreground=TEXT, font=fonts.body)
    style.configure("CardMuted.TLabel", background=SURFACE, foreground=MUTED, font=fonts.small)
    style.configure("CardH1.TLabel", background=SURFACE, foreground=TEXT, font=fonts.h1)
    style.configure("CardH2.TLabel", background=SURFACE, foreground=TEXT, font=fonts.h2)
    style.configure("Inset.TLabel", background=SURFACE_ALT, foreground=TEXT, font=fonts.body)
    style.configure("InsetMuted.TLabel", background=SURFACE_ALT, foreground=MUTED, font=fonts.small)
    style.configure("HeaderTitle.TLabel", background=SURFACE, foreground=TEXT, font=fonts.title)
    style.configure("HeaderSub.TLabel", background=SURFACE, foreground=MUTED, font=fonts.small)
    style.configure("Muted.TLabel", background=PAGE, foreground=MUTED, font=fonts.small)
    style.configure("Footer.TLabel", background=SURFACE, foreground=TEXT_SECONDARY, font=fonts.small)

    # Clean fallback ttk button styles
    style.configure(
        "Accent.TButton",
        background=ACCENT, foreground="#FFFFFF", font=fonts.button,
        borderwidth=0, focuscolor=ACCENT, padding=(16, 9),
    )
    style.map(
        "Accent.TButton",
        background=[("pressed", ACCENT_DARK), ("active", ACCENT_DARK), ("disabled", "#CBD5E1")],
        foreground=[("disabled", "#F8FAFC")],
    )
    style.configure(
        "Ghost.TButton",
        background=SURFACE, foreground=TEXT, font=fonts.small_bold,
        borderwidth=1, bordercolor=BORDER, focuscolor=SURFACE, padding=(12, 7),
    )
    style.map(
        "Ghost.TButton",
        background=[("pressed", "#E2E8F0"), ("active", SURFACE_HOVER), ("disabled", SURFACE_ALT)],
        foreground=[("disabled", "#9CA3AF")],
    )

    style.configure(
        "Stage.Horizontal.TProgressbar",
        troughcolor=BORDER, background=ACCENT, borderwidth=0,
        lightcolor=ACCENT, darkcolor=ACCENT, thickness=6,
    )

    # Modern spacious Treeview
    style.configure(
        "Steps.Treeview",
        background=SURFACE, fieldbackground=SURFACE, foreground=TEXT,
        rowheight=30, borderwidth=0, relief="flat", font=fonts.small,
    )
    style.layout("Steps.Treeview", [("Steps.Treeview.treearea", {"sticky": "nswe"})])
    style.configure(
        "Steps.Treeview.Heading",
        background=SURFACE_ALT, foreground=MUTED, font=fonts.micro,
        relief="flat", borderwidth=0, padding=(10, 8),
    )
    style.map("Steps.Treeview.Heading", background=[("active", SURFACE_ALT)])
    style.map(
        "Steps.Treeview",
        background=[("selected", ACCENT_SOFT)],
        foreground=[("selected", TEXT)],
    )

    style.configure("TSeparator", background=BORDER)

    # Subtle flat scrollbars without chunky arrow buttons
    for orient, layout_name in (
        ("Vertical", "Vertical.TScrollbar"),
        ("Horizontal", "Horizontal.TScrollbar"),
    ):
        style.configure(
            layout_name,
            background="#CBD5E1",
            troughcolor=SURFACE_ALT,
            bordercolor=SURFACE_ALT,
            lightcolor="#CBD5E1",
            darkcolor="#CBD5E1",
            borderwidth=0,
            arrowsize=0,
            width=8,
        )
        style.map(
            layout_name,
            background=[("active", "#94A3B8"), ("pressed", "#64748B")],
        )
    return fonts
