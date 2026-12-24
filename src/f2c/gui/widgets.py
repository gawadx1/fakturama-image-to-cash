"""Modern composite widgets shared across the desktop front end.

Uses PIL supersampled rounded-rectangle rendering for crisp anti-aliased
buttons, pills, and badges without adding any external GUI dependencies.
"""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Tuple

from . import theme

# Cache of rendered rounded-rectangle PhotoImages keyed by geometry & colours.
_SHAPE_CACHE: Dict[Tuple, object] = {}


def _hex_to_rgba(color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def rounded_rect_photo(
    width: int,
    height: int,
    radius: int,
    fill: str,
    bg: str,
    outline: Optional[str] = None,
    outline_width: int = 1,
):
    """Render an anti-aliased rounded rectangle as a Tk PhotoImage."""
    w = max(4, int(width))
    h = max(4, int(height))
    r = max(1, min(int(radius), w // 2, h // 2))
    key = (w, h, r, fill, bg, outline, outline_width)
    cached = _SHAPE_CACHE.get(key)
    if cached is not None:
        return cached

    from PIL import Image, ImageDraw, ImageTk

    scale = 2
    img = Image.new("RGBA", (w * scale, h * scale), _hex_to_rgba(bg))
    draw = ImageDraw.Draw(img)
    pad = scale if outline else 0
    box = [pad, pad, w * scale - 1 - pad, h * scale - 1 - pad]
    draw.rounded_rectangle(
        box,
        radius=r * scale,
        fill=_hex_to_rgba(fill),
        outline=_hex_to_rgba(outline) if outline else None,
        width=outline_width * scale if outline else 0,
    )
    out = img.resize((w, h), Image.Resampling.LANCZOS)
    photo = ImageTk.PhotoImage(out)
    # Keep cache bounded so window resizes never leak memory
    if len(_SHAPE_CACHE) > 256:
        _SHAPE_CACHE.clear()
    _SHAPE_CACHE[key] = photo
    return photo


def rounded_thumbnail(path: Path, max_w: int, max_h: int, radius: int, bg: str):
    """Load an image, fit inside (max_w, max_h), and clip with rounded corners."""
    from PIL import Image, ImageDraw, ImageOps, ImageTk

    img = Image.open(path).convert("RGBA")
    img = ImageOps.contain(img, (max(40, max_w), max(40, max_h)), Image.Resampling.LANCZOS)
    w, h = img.size
    r = max(2, min(radius, w // 4, h // 4))

    mask = Image.new("L", (w * 2, h * 2), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], radius=r * 2, fill=255)
    mask = mask.resize((w, h), Image.Resampling.LANCZOS)

    backdrop = Image.new("RGBA", (w, h), _hex_to_rgba(bg))
    backdrop.paste(img, (0, 0), mask)
    return ImageTk.PhotoImage(backdrop)


def make_brand_icon(size: int = 34, bg: str = theme.SIDEBAR_BG):
    """Render a crisp geometric monogram badge for the sidebar header."""
    from PIL import Image, ImageDraw, ImageTk

    s = size * 2
    img = Image.new("RGBA", (s, s), _hex_to_rgba(bg))
    draw = ImageDraw.Draw(img)
    # Rounded indigo tile
    draw.rounded_rectangle([2, 2, s - 3, s - 3], radius=16, fill=_hex_to_rgba(theme.ACCENT))
    # Subtle stylized document + arrow glyph inside
    draw.rounded_rectangle(
        [16, 14, 42, 48], radius=4, outline=(255, 255, 255, 235), width=4
    )
    draw.line([(23, 24), (35, 24)], fill=(255, 255, 255, 235), width=3)
    draw.line([(23, 32), (35, 32)], fill=(255, 255, 255, 200), width=3)
    # Emerald check dot on bottom-right corner
    draw.ellipse([36, 36, 56, 56], fill=_hex_to_rgba("#10B981"), outline=_hex_to_rgba(theme.ACCENT), width=3)
    draw.line([(42, 46), (45, 50), (51, 42)], fill=(255, 255, 255, 255), width=3)
    return ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))


# --------------------------------------------------------------------------- #
# RoundedButton
# --------------------------------------------------------------------------- #
class RoundedButton(tk.Canvas):
    """Crisp anti-aliased rounded button with hover, press, and disabled states.

    Exposes a ttk-compatible `.state([...])` method so existing state-toggling
    code works unchanged.
    """

    VARIANTS = {
        "primary": {
            "bg": theme.ACCENT,
            "hover": theme.ACCENT_DARK,
            "pressed": "#3730A3",
            "disabled_bg": "#373B4D",
            "fg": "#FFFFFF",
            "disabled_fg": "#9CA3AF",
            "outline": None,
        },
        "rail": {
            "bg": theme.SIDEBAR_CARD,
            "hover": theme.SIDEBAR_HOVER,
            "pressed": "#2C3245",
            "disabled_bg": "#151820",
            "fg": theme.SIDEBAR_TEXT,
            "disabled_fg": "#555D70",
            "outline": theme.SIDEBAR_BORDER,
        },
        "rail_subtle": {
            "bg": "#181B23",
            "hover": theme.SIDEBAR_HOVER,
            "pressed": "#2B3143",
            "disabled_bg": "#14171F",
            "fg": "#D1D5DB",
            "disabled_fg": "#4B5263",
            "outline": theme.SIDEBAR_BORDER,
        },
        "ghost": {
            "bg": theme.SURFACE,
            "hover": theme.SURFACE_HOVER,
            "pressed": "#E2E8F0",
            "disabled_bg": theme.SURFACE_ALT,
            "fg": theme.TEXT,
            "disabled_fg": "#9CA3AF",
            "outline": theme.BORDER_STRONG,
        },
        "soft": {
            "bg": theme.ACCENT_SOFT,
            "hover": "#E0E7FF",
            "pressed": "#C7D2FE",
            "disabled_bg": theme.SURFACE_ALT,
            "fg": theme.ACCENT_DARK,
            "disabled_fg": "#9CA3AF",
            "outline": None,
        },
        "danger": {
            "bg": "#DC2626",
            "hover": "#B91C1C",
            "pressed": "#991B1B",
            "disabled_bg": "#181B23",
            "fg": "#FFFFFF",
            "disabled_fg": "#4B5263",
            "outline": theme.SIDEBAR_BORDER,
        },
    }

    def __init__(
        self,
        master,
        text: str,
        command: Optional[Callable[[], None]] = None,
        variant: str = "primary",
        fonts=None,
        height: int = 38,
        radius: int = 9,
        parent_bg: Optional[str] = None,
        font=None,
        width: int = 0,
    ):
        self._parent_bg = parent_bg or (
            theme.SIDEBAR_BG if variant in ("primary", "rail", "rail_subtle", "danger") else theme.SURFACE
        )
        super().__init__(
            master,
            height=height,
            width=width or 100,
            bg=self._parent_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._text = text
        self._command = command
        self._variant = variant
        self._radius = radius
        self._height = height
        self._font = font or (fonts.button if fonts else ("Segoe UI", 10, "bold"))
        self._disabled = False
        self._hovered = False
        self._pressed = False
        self._photo = None

        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def state(self, statespec=None):
        """Mimic ttk.Widget.state(['disabled'] / ['!disabled'])."""
        if statespec is None:
            return ("disabled",) if self._disabled else ()
        if isinstance(statespec, str):
            statespec = [statespec]
        for s in statespec:
            if s == "disabled":
                self._disabled = True
            elif s == "!disabled":
                self._disabled = False
        self.configure(cursor="arrow" if self._disabled else "hand2")
        self._redraw()
        return ()

    def set_text(self, text: str) -> None:
        self._text = text
        self._redraw()

    def _on_enter(self, _e) -> None:
        if not self._disabled:
            self._hovered = True
            self._redraw()

    def _on_leave(self, _e) -> None:
        self._hovered = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _e) -> None:
        if not self._disabled:
            self._pressed = True
            self._redraw()

    def _on_release(self, event) -> None:
        if self._disabled:
            return
        was_pressed = self._pressed
        self._pressed = False
        inside = 0 <= event.x <= self.winfo_width() and 0 <= event.y <= self.winfo_height()
        self._redraw()
        if was_pressed and inside and self._command:
            self._command()

    def _redraw(self) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2 or h <= 2:
            return
        v = self.VARIANTS.get(self._variant, self.VARIANTS["primary"])
        if self._disabled:
            fill = v["disabled_bg"]
            fg = v["disabled_fg"]
        elif self._pressed:
            fill = v["pressed"]
            fg = v["fg"]
        elif self._hovered:
            fill = v["hover"]
            fg = v["fg"]
        else:
            fill = v["bg"]
            fg = v["fg"]

        self.delete("all")
        self._photo = rounded_rect_photo(
            w, h, self._radius, fill=fill, bg=self._parent_bg, outline=v["outline"]
        )
        self.create_image(0, 0, anchor="nw", image=self._photo)
        self.create_text(
            w // 2, h // 2, text=self._text, fill=fg, font=self._font, anchor="center"
        )


# --------------------------------------------------------------------------- #
# Card
# --------------------------------------------------------------------------- #
class Card(tk.Frame):
    """Elevated white surface with an ultra-soft hairline border and clean header."""

    def __init__(
        self,
        master,
        title: str = "",
        subtitle: str = "",
        fonts=None,
        pad: int = 16,
    ):
        self._outer = tk.Frame(master, bg=theme.BORDER)
        super().__init__(self._outer, bg=theme.SURFACE, padx=pad, pady=pad)
        super().pack(fill="both", expand=True, padx=1, pady=1)
        self.fonts = fonts
        self.body = self
        self.header_actions: Optional[tk.Frame] = None

        if title:
            head = tk.Frame(self, bg=theme.SURFACE)
            head.pack(fill="x", pady=(0, 12))

            self.header_actions = tk.Frame(head, bg=theme.SURFACE)
            self.header_actions.pack(side="right", anchor="ne", padx=(8, 0))

            titles = tk.Frame(head, bg=theme.SURFACE)
            titles.pack(side="left", fill="x", expand=True)
            tk.Label(
                titles,
                text=title,
                bg=theme.SURFACE,
                fg=theme.TEXT,
                font=fonts.h1 if fonts else ("Segoe UI", 12, "bold"),
                anchor="w",
            ).pack(anchor="w")
            if subtitle:
                tk.Label(
                    titles,
                    text=subtitle,
                    bg=theme.SURFACE,
                    fg=theme.MUTED,
                    font=fonts.small if fonts else ("Segoe UI", 9),
                    anchor="w",
                ).pack(anchor="w", pady=(2, 0))

    def place_in(self, **kwargs) -> "Card":
        self._outer.pack(**kwargs)
        return self

    def grid_in(self, **kwargs) -> "Card":
        self._outer.grid(**kwargs)
        return self


# --------------------------------------------------------------------------- #
# Chip (Status Pill)
# --------------------------------------------------------------------------- #
class Chip(tk.Canvas):
    """Smooth rounded status pill with a subtle status dot."""

    def __init__(
        self,
        master,
        text: str = "Ready",
        status: str = "idle",
        fonts=None,
        parent_bg: str = theme.SURFACE,
        height: int = 26,
    ):
        super().__init__(
            master, height=height, width=96, bg=parent_bg, bd=0, highlightthickness=0
        )
        self._parent_bg = parent_bg
        self._height = height
        self._font = (fonts.family if fonts else "Segoe UI", 8, "bold")
        self._text = text
        self._status = status
        self._photo = None
        self.set(text, status)

    def set(self, text: str, status: str) -> None:
        self._text = text
        self._status = status
        fg, bg = theme.status_colours(status)
        # Estimate pill width cleanly from label length
        w = max(72, len(text) * 7 + 34)
        h = self._height
        self.configure(width=w, height=h)
        self.delete("all")
        self._photo = rounded_rect_photo(w, h, h // 2, fill=bg, bg=self._parent_bg)
        self.create_image(0, 0, anchor="nw", image=self._photo)
        # Status dot
        cy = h // 2
        self.create_oval(11, cy - 3, 17, cy + 3, fill=fg, outline="")
        self.create_text(23, cy, text=text, fill=fg, font=self._font, anchor="w")


# --------------------------------------------------------------------------- #
# StageItem (Interactive Dark Sidebar Pipeline Step)
# --------------------------------------------------------------------------- #
class StageItem(tk.Frame):
    """Interactive pipeline stage row in the obsidian navigation rail."""

    def __init__(
        self,
        master,
        number: int,
        name: str,
        hint: str,
        fonts,
        on_click: Optional[Callable[[int], None]] = None,
    ):
        super().__init__(master, bg=theme.SIDEBAR_BG, cursor="hand2")
        self.number = number
        self.fonts = fonts
        self._on_click = on_click
        self._status = "idle"
        self._active = False
        self._hovered = False

        # Left active indicator bar
        self._bar = tk.Frame(self, bg=theme.SIDEBAR_BG, width=3)
        self._bar.pack(side="left", fill="y", pady=4)

        self._inner = tk.Frame(self, bg=theme.SIDEBAR_BG, padx=10, pady=8)
        self._inner.pack(side="left", fill="both", expand=True)

        # Circular-feel badge (retains .badge Label for _write_state compatibility)
        fg, bg = theme.rail_status_colours("idle")
        self.badge = tk.Label(
            self._inner,
            text=str(number),
            bg=bg,
            fg=fg,
            font=(fonts.family, 9, "bold"),
            width=3,
            height=1,
            bd=0,
            pady=2,
            cursor="hand2",
        )
        self.badge.pack(side="left", padx=(0, 10))

        text_box = tk.Frame(self._inner, bg=theme.SIDEBAR_BG, cursor="hand2")
        text_box.pack(side="left", fill="x", expand=True)
        self._text_box = text_box

        self.name = tk.Label(
            text_box,
            text=name,
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_TEXT,
            font=(fonts.family, 10, "bold"),
            anchor="w",
            cursor="hand2",
        )
        self.name.pack(fill="x")

        self.hint = tk.Label(
            text_box,
            text=hint,
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_MUTED,
            font=(fonts.family, 8),
            anchor="w",
            cursor="hand2",
        )
        self.hint.pack(fill="x", pady=(1, 0))

        for w in (self, self._bar, self._inner, self.badge, text_box, self.name, self.hint):
            w.bind("<Button-1>", self._handle_click)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    def _handle_click(self, _e) -> None:
        if self._on_click:
            self._on_click(self.number)

    def _on_enter(self, _e) -> None:
        self._hovered = True
        self._paint_bg()

    def _on_leave(self, _e) -> None:
        self._hovered = False
        self._paint_bg()

    def set_active(self, active: bool) -> None:
        self._active = active
        self._paint_bg()

    def _paint_bg(self) -> None:
        if self._active:
            bg = theme.SIDEBAR_ACTIVE
            bar = theme.ACCENT_RAIL
        elif self._hovered:
            bg = theme.SIDEBAR_HOVER
            bar = theme.SIDEBAR_HOVER
        else:
            bg = theme.SIDEBAR_BG
            bar = theme.SIDEBAR_BG

        self.configure(bg=bg)
        self._bar.configure(bg=bar)
        self._inner.configure(bg=bg)
        self._text_box.configure(bg=bg)
        self.name.configure(bg=bg)
        self.hint.configure(bg=bg)

    def set_status(self, status: str, hint: Optional[str] = None) -> None:
        self._status = status
        fg, bg = theme.rail_status_colours(status)
        glyph = {
            "ok": "✓",
            "failed": "!",
            "running": "●",
            "manual-review": "!",
        }.get(status, str(self.number))
        self.badge.configure(text=glyph, bg=bg, fg=fg)
        if hint is not None:
            hint_fg = fg if status in ("ok", "failed", "running", "manual-review") else theme.SIDEBAR_MUTED
            self.hint.configure(text=hint, fg=hint_fg)


# --------------------------------------------------------------------------- #
# SegmentedControl (Top Bar Workspace Pill Tabs)
# --------------------------------------------------------------------------- #
class SegmentedControl(tk.Frame):
    """Modern pill-style segmented tab switcher."""

    def __init__(
        self,
        master,
        items: List[Tuple[int, str]],
        fonts,
        on_select: Callable[[int], None],
    ):
        super().__init__(master, bg="#EEF1F6", padx=4, pady=4)
        self.fonts = fonts
        self._on_select = on_select
        self._buttons: Dict[int, tk.Label] = {}
        self._active: Optional[int] = None

        for key, label in items:
            lbl = tk.Label(
                self,
                text=label,
                bg="#EEF1F6",
                fg=theme.MUTED,
                font=fonts.small_bold,
                padx=14,
                pady=5,
                cursor="hand2",
            )
            lbl.pack(side="left", padx=(0, 2))
            lbl.bind("<Button-1>", lambda _e, k=key: self._on_select(k))
            lbl.bind("<Enter>", lambda _e, k=key: self._hover(k, True))
            lbl.bind("<Leave>", lambda _e, k=key: self._hover(k, False))
            self._buttons[key] = lbl

    def _hover(self, key: int, entering: bool) -> None:
        if key == self._active:
            return
        self._buttons[key].configure(
            fg=theme.TEXT if entering else theme.MUTED,
            bg="#E4E9F1" if entering else "#EEF1F6",
        )

    def set_active(self, key: int) -> None:
        self._active = key
        for k, lbl in self._buttons.items():
            if k == key:
                lbl.configure(bg=theme.SURFACE, fg=theme.TEXT)
            else:
                lbl.configure(bg="#EEF1F6", fg=theme.MUTED)


# --------------------------------------------------------------------------- #
# Metric (Modern KPI Card)
# --------------------------------------------------------------------------- #
class Metric(tk.Frame):
    """Clean standalone stat card for OCR metrics and pipeline summaries."""

    def __init__(
        self,
        master,
        caption: str,
        value: str,
        fonts,
        colour: str = theme.TEXT,
        sub: str = "",
    ):
        super().__init__(master, bg=theme.BORDER)
        inner = tk.Frame(self, bg=theme.SURFACE, padx=14, pady=12)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Label(
            inner,
            text=caption.upper(),
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=fonts.micro,
            anchor="w",
        ).pack(anchor="w")

        self.value = tk.Label(
            inner,
            text=value,
            bg=theme.SURFACE,
            fg=colour,
            font=fonts.number,
            anchor="w",
        )
        self.value.pack(anchor="w", pady=(4, 0))

        self.sub = None
        if sub is not None:
            self.sub = tk.Label(
                inner,
                text=sub,
                bg=theme.SURFACE,
                fg=theme.MUTED,
                font=fonts.tiny,
                anchor="w",
            )
            if sub:
                self.sub.pack(anchor="w", pady=(2, 0))

    def set(self, value: str, colour: Optional[str] = None, sub: Optional[str] = None) -> None:
        self.value.configure(text=value)
        if colour:
            self.value.configure(fg=colour)
        if sub is not None and self.sub is not None:
            self.sub.configure(text=sub)
            if sub and not self.sub.winfo_ismapped():
                self.sub.pack(anchor="w", pady=(2, 0))


# --------------------------------------------------------------------------- #
# SummaryTile (Compact Hero Card for Extracted Order Overview)
# --------------------------------------------------------------------------- #
class SummaryTile(tk.Frame):
    """Compact highlighted overview card for the Order Validation screen."""

    def __init__(self, master, caption: str, fonts):
        super().__init__(master, bg=theme.BORDER)
        inner = tk.Frame(self, bg=theme.SURFACE, padx=14, pady=10)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Label(
            inner,
            text=caption.upper(),
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=fonts.micro,
            anchor="w",
        ).pack(anchor="w")

        self.primary = tk.Label(
            inner,
            text="—",
            bg=theme.SURFACE,
            fg=theme.TEXT,
            font=fonts.hero_value,
            anchor="w",
        )
        self.primary.pack(anchor="w", pady=(3, 0))

        self.secondary = tk.Label(
            inner,
            text="awaiting extraction",
            bg=theme.SURFACE,
            fg=theme.MUTED,
            font=fonts.tiny,
            anchor="w",
        )
        self.secondary.pack(anchor="w", pady=(2, 0))

    def set(self, primary: str, secondary: str = "", colour: str = theme.TEXT) -> None:
        self.primary.configure(text=primary, fg=colour)
        self.secondary.configure(text=secondary)


# --------------------------------------------------------------------------- #
# MonoPanel
# --------------------------------------------------------------------------- #
class MonoPanel(tk.Frame):
    """Clean inset monospace viewer with semantic text tags and flat scrollbars."""

    def __init__(self, master, fonts, wrap: str = "none", height: int = 10):
        super().__init__(master, bg=theme.BORDER)
        inner = tk.Frame(self, bg=theme.SURFACE_ALT)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.text = tk.Text(
            inner,
            wrap=wrap,
            width=1,
            height=height,
            bd=0,
            padx=14,
            pady=12,
            bg=theme.SURFACE_ALT,
            fg=theme.TEXT,
            font=fonts.mono,
            insertwidth=0,
            highlightthickness=0,
            relief="flat",
            spacing1=2,
            spacing3=2,
            selectbackground=theme.ACCENT_SOFT,
            selectforeground=theme.TEXT,
        )
        vs = ttk.Scrollbar(inner, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=vs.set)
        vs.pack(side="right", fill="y")

        if wrap == "none":
            hs = ttk.Scrollbar(inner, orient="horizontal", command=self.text.xview)
            self.text.configure(xscrollcommand=hs.set)
            hs.pack(side="bottom", fill="x")

        self.text.pack(side="left", fill="both", expand=True)
        self.text.configure(state="disabled")

        self.text.tag_configure("dim", foreground=theme.MUTED)
        self.text.tag_configure("ok", foreground=theme.OK)
        self.text.tag_configure("warn", foreground=theme.WARN)
        self.text.tag_configure("err", foreground=theme.ERR)
        self.text.tag_configure("key", foreground=theme.ACCENT_DARK)
        self.text.tag_configure("head", foreground=theme.TEXT, font=(fonts.mono_family, 9, "bold"))

    def set(self, content: str) -> None:
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.configure(state="disabled")

    def append(self, content: str, tag: str = "") -> None:
        self.text.configure(state="normal")
        self.text.insert("end", content, tag or ())
        self.text.see("end")
        self.text.configure(state="disabled")

    def get_text(self) -> str:
        return self.text.get("1.0", "end-1c")

    def scroll_top(self) -> None:
        self.text.yview_moveto(0.0)

    def clear(self) -> None:
        self.set("")


# --------------------------------------------------------------------------- #
# SmoothProgressBar
# --------------------------------------------------------------------------- #
class SmoothProgressBar(tk.Canvas):
    """Minimal 6px rounded progress capsule with smooth indeterminate animation."""

    def __init__(self, master, length: int = 200, parent_bg: str = theme.SURFACE):
        super().__init__(
            master, width=length, height=8, bg=parent_bg, bd=0, highlightthickness=0
        )
        self._length = length
        self._mode = "determinate"
        self._value = 0.0
        self._running = False
        self._pos = 0.0
        self._after_id = None
        self._draw()

    def configure(self, cnf=None, **kw):
        if "mode" in kw:
            self._mode = kw.pop("mode")
            self._draw()
        if kw or cnf:
            return super().configure(cnf, **kw)
        return None

    def set_value(self, fraction: float) -> None:
        self._value = max(0.0, min(1.0, float(fraction)))
        self._draw()

    def start(self, interval: int = 18) -> None:
        if self._running:
            return
        self._running = True
        self._tick(max(16, int(interval)))

    def stop(self) -> None:
        self._running = False
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self._pos = 0.0
        self._draw()

    def _tick(self, interval: int) -> None:
        if not self._running:
            return
        self._pos = (self._pos + 0.035) % 1.35
        self._draw()
        self._after_id = self.after(interval, lambda: self._tick(interval))

    def _draw(self) -> None:
        self.delete("all")
        w = max(20, self._length)
        # Trough
        self.create_line(4, 4, w - 4, 4, fill=theme.BORDER, width=6, capstyle="round")
        if self._mode == "indeterminate" and self._running:
            seg = max(36, int(w * 0.30))
            x0 = int((self._pos - 0.30) * w)
            x1 = x0 + seg
            cx0 = max(4, x0)
            cx1 = min(w - 4, x1)
            if cx1 > cx0:
                self.create_line(cx0, 4, cx1, 4, fill=theme.ACCENT, width=6, capstyle="round")
        elif self._value > 0.0:
            x1 = max(8, int(4 + (w - 8) * self._value))
            color = theme.OK if self._value >= 1.0 else theme.ACCENT
            self.create_line(4, 4, x1, 4, fill=color, width=6, capstyle="round")


# --------------------------------------------------------------------------- #
# ErrorBanner (Non-blocking inline error surface with details dialog)
# --------------------------------------------------------------------------- #
class ErrorBanner(tk.Frame):
    """Dismissible inline error strip displayed inside the workspace."""

    def __init__(self, master, fonts):
        super().__init__(master, bg="#FECACA")
        self.fonts = fonts
        self._title = ""
        self._message = ""
        self._traceback = ""

        inner = tk.Frame(self, bg=theme.ERR_BG, padx=14, pady=9)
        inner.pack(fill="x", padx=1, pady=1)

        actions = tk.Frame(inner, bg=theme.ERR_BG)
        actions.pack(side="right", padx=(8, 0))

        btn_det = tk.Label(
            actions,
            text="Details",
            bg=theme.ERR_BG,
            fg=theme.ERR,
            font=fonts.small_bold,
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_det.pack(side="left", padx=(0, 4))
        btn_det.bind("<Button-1>", lambda _e: self._show_details())

        btn_close = tk.Label(
            actions,
            text="✕",
            bg=theme.ERR_BG,
            fg=theme.ERR,
            font=fonts.small_bold,
            padx=6,
            pady=2,
            cursor="hand2",
        )
        btn_close.pack(side="left")
        btn_close.bind("<Button-1>", lambda _e: self.hide())

        self._label = tk.Label(
            inner,
            text="",
            bg=theme.ERR_BG,
            fg=theme.ERR,
            font=fonts.small_bold,
            anchor="w",
            justify="left",
        )
        self._label.pack(side="left", fill="x", expand=True)

    def show(self, stage: str, message: str, tb: str = "", before=None) -> None:
        self._title = "%s failed" % stage
        self._message = message
        self._traceback = tb
        short = message.splitlines()[0] if message else "Unexpected error"
        self._label.configure(text="⚠  %s — %s" % (self._title, short[:140]))
        if not self.winfo_ismapped():
            kw = {"fill": "x", "padx": 20, "pady": (12, 0)}
            if before is not None:
                kw["before"] = before
            self.pack(**kw)

    def hide(self) -> None:
        if self.winfo_ismapped():
            self.pack_forget()

    def _show_details(self) -> None:
        dlg = tk.Toplevel(self.winfo_toplevel())
        dlg.title(self._title or "Error details")
        dlg.geometry("740x460")
        dlg.configure(bg=theme.SURFACE)
        dlg.transient(self.winfo_toplevel())

        tk.Label(
            dlg,
            text=self._title,
            bg=theme.SURFACE,
            fg=theme.ERR,
            font=self.fonts.h1,
            anchor="w",
        ).pack(fill="x", padx=18, pady=(16, 4))

        panel = MonoPanel(dlg, self.fonts, wrap="word", height=18)
        panel.pack(fill="both", expand=True, padx=18, pady=(6, 14))
        panel.set("%s\n\n%s" % (self._message, self._traceback))

        RoundedButton(
            dlg,
            text="Close",
            command=dlg.destroy,
            variant="ghost",
            fonts=self.fonts,
            height=34,
            width=96,
            parent_bg=theme.SURFACE,
        ).pack(anchor="e", padx=18, pady=(0, 16))


# --------------------------------------------------------------------------- #
# Full-size Image Lightbox
# --------------------------------------------------------------------------- #
def open_image_lightbox(parent, path: Path, title: str, fonts) -> None:
    """Open a clean modal viewer for inspecting a source order or screenshot."""
    if not path or not Path(path).exists():
        return
    try:
        from PIL import Image, ImageOps, ImageTk

        win = tk.Toplevel(parent)
        win.title(title)
        win.configure(bg=theme.SIDEBAR_BG)
        win.transient(parent)

        sw = parent.winfo_screenwidth()
        sh = parent.winfo_screenheight()
        max_w = min(1280, sw - 120)
        max_h = min(840, sh - 160)

        img = Image.open(path)
        img = ImageOps.contain(img, (max_w, max_h), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(img)

        top = tk.Frame(win, bg=theme.SIDEBAR_BG, padx=16, pady=10)
        top.pack(fill="x")
        tk.Label(
            top, text=title, bg=theme.SIDEBAR_BG, fg=theme.SIDEBAR_TEXT, font=fonts.h2
        ).pack(side="left")
        tk.Label(
            top,
            text=Path(path).name,
            bg=theme.SIDEBAR_BG,
            fg=theme.SIDEBAR_MUTED,
            font=fonts.small,
        ).pack(side="right")

        lbl = tk.Label(win, image=photo, bg=theme.SIDEBAR_BG, bd=0)
        lbl.image = photo  # keep reference
        lbl.pack(padx=16, pady=(0, 16))
        win.bind("<Escape>", lambda _e: win.destroy())
    except Exception:
        pass
