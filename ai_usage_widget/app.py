"""The always-on-top Tk panel."""

from __future__ import annotations

import socket
import sys
import time
import tkinter as tk
import webbrowser
from tkinter import font as tkfont
from typing import Any

from . import config, sources
from .sources import Reading, Window

BG = "#0e1525"
CARD = "#121b2e"
TRACK = "#27324a"
TEXT = "#f2f4f8"
MUTED = "#8b96ab"
WARN = "#f5c542"
DANGER = "#ef5350"
ACCENT = {"claude": "#e8893a", "chatgpt": "#19c39a"}
TITLE = {"claude": "Claude", "chatgpt": "ChatGPT (Codex)"}

HINTS = {
    ("claude", "no-claude-snapshot"): "Todavía sin dato. Abrí Claude Code y mandá un mensaje: ahí se toma el consumo.",
    ("claude", "unreadable"): "No pude leer el último dato de Claude. Se vuelve a escribir con el próximo mensaje en Claude Code.",
    ("chatgpt", "no-codex-sessions"): "No encontré sesiones de Codex en esta PC. El chat de ChatGPT no publica su límite; podés verlo en la web.",
    ("chatgpt", "no-codex-limits"): "Codex todavía no anotó tus límites. Aparecen después de tu próximo mensaje en Codex.",
}

SINGLE_INSTANCE_PORT = 47613


def bar_color(pct: float | None, accent: str) -> str:
    if pct is None:
        return MUTED
    if pct >= 90:
        return DANGER
    if pct >= 75:
        return WARN
    return accent


class UsageWidget:
    def __init__(self, root: tk.Tk, cfg: dict[str, Any]):
        self.root = root
        self.cfg = cfg
        self._drag = (0, 0)
        self._job: str | None = None

        root.title("AI Usage")
        root.configure(bg=BG)
        root.overrideredirect(True)
        root.attributes("-topmost", bool(cfg.get("always_on_top", True)))
        try:
            root.attributes("-alpha", 0.97)
        except tk.TclError:
            pass

        self.f_title = tkfont.Font(family=self._family(), size=11, weight="bold")
        self.f_label = tkfont.Font(family=self._family(), size=10, weight="bold")
        self.f_pct = tkfont.Font(family=self._family(), size=12, weight="bold")
        self.f_small = tkfont.Font(family=self._family(), size=9)

        self.outer = tk.Frame(root, bg=BG, padx=10, pady=8)
        self.outer.pack(fill="both", expand=True)
        self._build_header()
        self.body = tk.Frame(self.outer, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.footer = tk.Label(self.outer, bg=BG, fg=MUTED, font=self.f_small)
        self.footer.pack(pady=(4, 0))

        self.menu = tk.Menu(root, tearoff=0)
        self._build_menu()
        for w in (root, self.outer, self.header, self.title_lbl):
            w.bind("<Button-3>", self._popup)

        self._place()
        self.refresh()

    # ---------------------------------------------------------------- layout

    @staticmethod
    def _family() -> str:
        return "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"

    def _build_header(self) -> None:
        self.header = tk.Frame(self.outer, bg=BG)
        self.header.pack(fill="x", pady=(0, 6))
        self.title_lbl = tk.Label(self.header, text="●  IA · Uso", bg=BG, fg=ACCENT["claude"], font=self.f_title)
        self.title_lbl.pack(side="left")
        for w in (self.header, self.title_lbl):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
            w.bind("<ButtonRelease-1>", self._end_drag)
        buttons = [
            ("✕", "Cerrar", self.quit),
            ("–", "Compacto / completo", self.toggle_compact),
            ("⊙", "Siempre arriba", self.toggle_topmost),
            ("↻", "Actualizar", self.refresh),
        ]
        self.pin_btn = None
        for text, tip, cmd in buttons:
            b = tk.Label(self.header, text=text, bg=BG, fg=TEXT, font=self.f_title, cursor="hand2", padx=5)
            b.pack(side="right")
            b.bind("<Button-1>", lambda _e, c=cmd: c())
            if text == "⊙":
                self.pin_btn = b
        self._paint_pin()

    def _build_menu(self) -> None:
        m = self.menu
        m.delete(0, "end")
        m.add_command(label="Ver uso de Claude en la web", command=lambda: webbrowser.open(self.cfg["claude_usage_url"]))
        m.add_command(label="Ver uso de ChatGPT (Codex) en la web", command=lambda: webbrowser.open(self.cfg["chatgpt_usage_url"]))
        m.add_separator()
        m.add_command(label=("Ocultar" if self.cfg.get("show_claude", True) else "Mostrar") + " Claude", command=lambda: self._toggle("show_claude"))
        m.add_command(label=("Ocultar" if self.cfg.get("show_chatgpt", True) else "Mostrar") + " ChatGPT", command=lambda: self._toggle("show_chatgpt"))
        m.add_command(label="Modo compacto / completo", command=self.toggle_compact)
        m.add_command(label="Siempre arriba: " + ("sí" if self.cfg.get("always_on_top", True) else "no"), command=self.toggle_topmost)
        m.add_separator()
        m.add_command(label="Salir", command=self.quit)

    def _place(self) -> None:
        self.root.update_idletasks()
        x, y = self.cfg.get("x"), self.cfg.get("y")
        if not isinstance(x, int) or not isinstance(y, int):
            x = self.root.winfo_screenwidth() - 340
            y = 60
        # keep it on screen if the monitor layout changed
        x = max(0, min(x, self.root.winfo_screenwidth() - 120))
        y = max(0, min(y, self.root.winfo_screenheight() - 60))
        self.root.geometry(f"+{x}+{y}")

    # ---------------------------------------------------------------- rendering

    def refresh(self) -> None:
        if self._job:
            self.root.after_cancel(self._job)
        readings = sources.read_all(self.cfg)
        now = time.time()
        for child in self.body.winfo_children():
            child.destroy()
        if not readings:
            tk.Label(self.body, text="Nada para mostrar (clic derecho → Mostrar).", bg=BG, fg=MUTED, font=self.f_small).pack()
        for reading in readings:
            if self.cfg.get("compact"):
                self._render_compact(reading, now)
            else:
                self._render_full(reading, now)
        self.footer.configure(text=f"Actualizado {time.strftime('%H:%M:%S')}")
        self.footer.pack_forget() if self.cfg.get("compact") else self.footer.pack(pady=(4, 0))
        self._job = self.root.after(int(self.cfg.get("refresh_seconds", 30)) * 1000, self.refresh)

    def _stale(self, reading: Reading, now: float) -> bool:
        if reading.captured_at is None:
            return False
        return now - reading.captured_at > 60 * float(self.cfg.get("stale_after_minutes", 60))

    def _render_full(self, reading: Reading, now: float) -> None:
        accent = ACCENT[reading.provider]
        section = tk.Frame(self.body, bg=BG)
        section.pack(fill="x", pady=(2, 6))
        head = tk.Frame(section, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text=TITLE[reading.provider], bg=BG, fg=accent, font=self.f_label).pack(side="left")
        if reading.ok:
            note = f"vía {reading.source} · {sources.age_text(reading.captured_at, now)}"
            if self._stale(reading, now):
                note += " (puede estar viejo)"
            tk.Label(head, text=note, bg=BG, fg=MUTED, font=self.f_small).pack(side="right")
            for win in reading.windows:
                self._render_card(section, win, accent, now, dim=self._stale(reading, now))
        else:
            hint = HINTS.get((reading.provider, reading.problem or ""), "Sin datos por ahora.")
            card = tk.Frame(section, bg=CARD, highlightbackground=MUTED, highlightthickness=1, padx=10, pady=8)
            card.pack(fill="x", pady=(4, 0))
            tk.Label(card, text=hint, bg=CARD, fg=MUTED, font=self.f_small, wraplength=270, justify="left").pack(anchor="w")

    def _render_card(self, parent: tk.Widget, win: Window, accent: str, now: float, dim: bool) -> None:
        pct = win.effective_percent(now)
        color = MUTED if dim else bar_color(pct, accent)
        card = tk.Frame(parent, bg=CARD, highlightbackground=accent, highlightthickness=1, padx=12, pady=8)
        card.pack(fill="x", pady=(4, 0))
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text=sources.window_label(win.minutes), bg=CARD, fg=TEXT, font=self.f_label).pack(side="left")
        tk.Label(top, text="—" if pct is None else f"{pct:.0f}%", bg=CARD, fg=color, font=self.f_pct).pack(side="right")
        bar = tk.Canvas(card, height=8, width=270, bg=CARD, highlightthickness=0)
        bar.pack(fill="x", pady=(6, 4))
        bar.create_rectangle(0, 0, 270, 8, fill=TRACK, outline="")
        if pct:
            bar.create_rectangle(0, 0, max(3, int(270 * min(pct, 100) / 100)), 8, fill=color, outline="")
        tk.Label(card, text=sources.reset_text(win, now), bg=CARD, fg=MUTED, font=self.f_small).pack(anchor="w")

    def _render_compact(self, reading: Reading, now: float) -> None:
        accent = ACCENT[reading.provider]
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text=TITLE[reading.provider].split(" ")[0], bg=BG, fg=accent, font=self.f_label, width=8, anchor="w").pack(side="left")
        if not reading.ok:
            tk.Label(row, text="sin dato", bg=BG, fg=MUTED, font=self.f_small).pack(side="left")
            return
        for win in reading.windows:
            pct = win.effective_percent(now)
            txt = f"{sources.short_label(win.minutes)} {'—' if pct is None else f'{pct:.0f}%'}"
            tk.Label(row, text=txt, bg=BG, fg=bar_color(pct, accent), font=self.f_label, padx=6).pack(side="left")

    # ---------------------------------------------------------------- actions

    def _toggle(self, key: str) -> None:
        self.cfg[key] = not self.cfg.get(key, True)
        self._persist()
        self._build_menu()
        self.refresh()

    def toggle_compact(self) -> None:
        self._toggle("compact")

    def toggle_topmost(self) -> None:
        self.cfg["always_on_top"] = not self.cfg.get("always_on_top", True)
        self.root.attributes("-topmost", self.cfg["always_on_top"])
        self._paint_pin()
        self._persist()
        self._build_menu()

    def _paint_pin(self) -> None:
        if self.pin_btn is not None:
            self.pin_btn.configure(fg=ACCENT["claude"] if self.cfg.get("always_on_top", True) else MUTED)

    def _popup(self, event: tk.Event) -> None:
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _start_drag(self, event: tk.Event) -> None:
        self._drag = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())

    def _on_drag(self, event: tk.Event) -> None:
        self.root.geometry(f"+{event.x_root - self._drag[0]}+{event.y_root - self._drag[1]}")

    def _end_drag(self, _event: tk.Event) -> None:
        self._persist()

    def _persist(self) -> None:
        self.cfg["x"], self.cfg["y"] = self.root.winfo_x(), self.root.winfo_y()
        try:
            config.save(self.cfg)
        except OSError:
            pass

    def quit(self) -> None:
        self._persist()
        self.root.destroy()


def _claim_single_instance() -> socket.socket | None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", SINGLE_INSTANCE_PORT))
        sock.listen(1)
        return sock
    except OSError:
        sock.close()
        return None


def main(argv: list[str] | None = None) -> int:
    lock = _claim_single_instance()
    if lock is None:
        return 0  # already running
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    root = tk.Tk()
    UsageWidget(root, config.load())
    root.mainloop()
    lock.close()
    return 0
