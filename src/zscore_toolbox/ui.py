"""Tkinter UI components: thread-safe queue, ClickWindow, result/error popups."""

import queue
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog
from PIL import Image, ImageTk, ImageEnhance

# ---------------------------------------------------------------------------
# Thread-safe Tkinter dispatch
# ---------------------------------------------------------------------------

_tk_queue: queue.Queue = queue.Queue()
_root: tk.Tk | None = None


def run_in_tk(fn: Callable[[], None]) -> None:
    """Schedule *fn* to run on the Tkinter main thread."""
    _tk_queue.put(fn)


def tk_mainloop() -> None:
    """Create the hidden root window and start the Tkinter event loop.

    Must be called from the thread that will own all Tkinter widgets.
    """
    global _root
    _root = tk.Tk()
    _root.withdraw()

    def _poll():
        try:
            while True:
                fn = _tk_queue.get_nowait()
                fn()
        except queue.Empty:
            pass
        _root.after(POLL_INTERVAL_MS, _poll)

    _root.after(POLL_INTERVAL_MS, _poll)
    _root.mainloop()


def destroy_root() -> None:
    """Destroy the root window after a short delay (called from any thread)."""
    if _root:
        _root.after(POPUP_DESTROY_DELAY_MS, _root.destroy)


# ---------------------------------------------------------------------------
# UI constants
# ---------------------------------------------------------------------------

OVERLAY_BRIGHTNESS = 0.35
CLICK_DELAY_MS = 400
POLL_INTERVAL_MS = 50
POPUP_DESTROY_DELAY_MS = 100
BG_COLOR = "#1a1a2e"
BTN_COLOR = "#3d3d6b"


@dataclass(frozen=True)
class CsvInputOptions:
    """User input for a CSV-backed Z-score calculation."""

    file_path: Path
    value_column: str
    lookback: int
    symbol: str
    timeframe: str
    measurement_type: str
    sign_policy: str
    notes: str
    save_screenshot: bool

# ---------------------------------------------------------------------------
# Step definitions
# ---------------------------------------------------------------------------

STEPS = [
    ("+2 SD",   "#66ff99", "Click the +2 SD line"),
    ("+1 SD",   "#00e676", "Click the +1 SD line"),
    ("Mean",    "#00bfff", "Click the MEAN line"),
    ("-1 SD",   "#ff5252", "Click the -1 SD line"),
    ("-2 SD",   "#ff8888", "Click the -2 SD line"),
    ("Point",   "#ffd740", "Click the measurement POINT"),
]

# ---------------------------------------------------------------------------
# Interactive click window (full UX overhaul)
# ---------------------------------------------------------------------------


class ClickWindow:
    """Full-screen overlay that collects four clicks from the user."""

    PANEL_WIDTH = 260

    def __init__(self, image: Image.Image, done_callback: Callable[[list[tuple[int, int]] | None], None]) -> None:
        self.image = image
        self.done_callback = done_callback
        self.clicks: list[tuple[int, int]] = []
        self._tk_image = None
        self._h_line_id = None  # horizontal crosshair line
        self._coord_id = None   # coordinate label next to cursor

        self.win = tk.Toplevel(_root)
        self.win.attributes("-fullscreen", True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="black")
        self.win.title("Z-Score Toolbox")

        # --- Main canvas with darkened screenshot ---
        darkened = ImageEnhance.Brightness(image).enhance(OVERLAY_BRIGHTNESS)
        self._tk_image = ImageTk.PhotoImage(darkened)

        self.canvas = tk.Canvas(
            self.win,
            width=image.width,
            height=image.height,
            highlightthickness=0,
            cursor="none",
            bg="black",
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, anchor="nw", image=self._tk_image)

        # --- Left-side step panel ---
        self._build_step_panel()

        # --- ESC hint at bottom center ---
        self.canvas.create_text(
            image.width // 2, image.height - 30,
            text="Press ESC to cancel",
            fill="#888888", font=("Segoe UI", 12),
            anchor="s",
        )

        # --- Bindings ---
        self.win.bind("<Escape>", lambda _: self._cancel())
        self.canvas.bind("<Escape>", lambda _: self._cancel())
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)

        # Ensure ESC works immediately without needing a click first
        self.win.focus_force()

    # ----- step panel -----

    def _build_step_panel(self):
        """Draw the step-by-step instruction panel on the left side."""
        px = 20   # left padding
        py = 60   # top start
        lh = 52   # line height per step

        # Panel background
        self.canvas.create_rectangle(
            0, 0, self.PANEL_WIDTH, py + len(STEPS) * lh + 30,
            fill="#111122", outline="", stipple="",
        )
        # Semi-transparent effect via a darker rectangle
        self.canvas.create_rectangle(
            0, 0, self.PANEL_WIDTH, py + len(STEPS) * lh + 30,
            fill="#0a0a18", outline="",
        )

        self.canvas.create_text(
            px, 24, text="MEASUREMENT STEPS",
            fill="#aaaacc", font=("Segoe UI", 11, "bold"), anchor="nw",
        )

        self._step_markers = []
        self._step_labels = []
        self._step_checks = []
        for i, (name, color, instruction) in enumerate(STEPS):
            y = py + i * lh

            # Marker (circle indicator)
            marker = self.canvas.create_oval(
                px, y + 6, px + 16, y + 22,
                outline=color, width=2, fill="",
            )
            self._step_markers.append(marker)

            # Step label text
            label = self.canvas.create_text(
                px + 24, y + 4,
                text=f"Step {i+1}: {name}",
                fill="#666688", font=("Segoe UI", 11, "bold"), anchor="nw",
            )
            self._step_labels.append(label)

            # Instruction text
            instr = self.canvas.create_text(
                px + 24, y + 24,
                text=instruction,
                fill="#555577", font=("Segoe UI", 9), anchor="nw",
            )
            self._step_labels.append(instr)

            # Checkmark (hidden initially)
            check = self.canvas.create_text(
                px + 5, y + 7,
                text="\u2713", fill=color,
                font=("Segoe UI", 14, "bold"), anchor="nw",
                state="hidden",
            )
            self._step_checks.append(check)

        self._highlight_step(0)

    def _highlight_step(self, idx: int):
        """Highlight the current step and dim others."""
        for i, (name, color, instruction) in enumerate(STEPS):
            if i == idx:
                self.canvas.itemconfig(self._step_labels[i * 2], fill=color,
                                       font=("Segoe UI", 11, "bold"))
                self.canvas.itemconfig(self._step_labels[i * 2 + 1], fill="#aaaacc")
                self.canvas.itemconfig(self._step_markers[i], width=3)
            elif i < idx:
                # Completed — dimmed with check
                self.canvas.itemconfig(self._step_labels[i * 2], fill="#666688")
                self.canvas.itemconfig(self._step_labels[i * 2 + 1], fill="#555577")
            else:
                # Future
                self.canvas.itemconfig(self._step_labels[i * 2], fill="#444466")
                self.canvas.itemconfig(self._step_labels[i * 2 + 1], fill="#333355")

        # Update header with current step number
        if idx < len(STEPS):
            name, color, _ = STEPS[idx]
            self._ensure_header(idx, name, color)

    def _ensure_header(self, idx: int, name: str, color: str) -> None:
        """Show 'Step N/total — description' at top of panel."""
        tag = "step_header"
        self.canvas.delete(tag)
        total = len(STEPS)
        self.canvas.create_text(
            self.PANEL_WIDTH // 2, self.image.height - 70,
            text=f"Step {idx+1}/{total} — {name}",
            fill=color, font=("Segoe UI", 13, "bold"),
            anchor="s", tags=tag,
        )

    # ----- mouse interaction -----

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        """Draw a full-width horizontal crosshair and show step label."""
        x, y = event.x, event.y

        # Delete previous crosshair and coord label
        if self._h_line_id:
            self.canvas.delete(self._h_line_id)
        if self._coord_id:
            self.canvas.delete(self._coord_id)

        idx = len(self.clicks)
        if idx >= len(STEPS):
            return
        name, color, _ = STEPS[idx]

        # Full-width horizontal line
        self._h_line_id = self.canvas.create_line(
            0, y, self.image.width, y,
            fill=color, width=1, dash=(6, 4),
        )

        # Step label next to cursor
        self._coord_id = self.canvas.create_text(
            x + 20, y - 12,
            text=name,
            fill=color, font=("Segoe UI", 10, "bold"), anchor="w",
        )

    def _on_click(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        idx = len(self.clicks)
        if idx >= len(STEPS):
            return

        x, y = event.x, event.y
        self.clicks.append((x, y))

        name, color, _ = STEPS[idx]

        # Draw permanent full-width horizontal line at click position
        self.canvas.create_line(
            0, y, self.image.width, y,
            fill=color, width=2,
        )

        # Label centered on the line with a dark background for readability
        cx = self.image.width // 2
        label_text = f"{name}  (Y={y})"
        text_width = len(label_text) * 7  # ~7px per char for Segoe UI 10 bold
        pad_x, pad_y = 10, 4
        half_w = text_width // 2 + pad_x
        rect_top = y - 11
        rect_bottom = y + 11
        if rect_bottom - rect_top < 22:
            rect_top = y - 11
            rect_bottom = y + 11
        self.canvas.create_rectangle(
            cx - half_w, rect_top, cx + half_w, rect_bottom,
            fill="#111122", outline=color, width=1,
        )
        self.canvas.create_text(
            cx, y,
            text=label_text,
            fill=color, font=("Segoe UI", 10, "bold"), anchor="center",
        )

        # Small crosshair marker at click point
        r = 8
        self.canvas.create_line(x - r, y, x + r, y, fill=color, width=2)
        self.canvas.create_line(x, y - r, x, y + r, fill=color, width=2)

        # Update step panel: show check, highlight next
        self.canvas.itemconfig(self._step_checks[idx], state="normal")
        self.canvas.itemconfig(self._step_markers[idx], state="hidden")

        if len(self.clicks) == len(STEPS):
            # Remove crosshair line and coord
            if self._h_line_id:
                self.canvas.delete(self._h_line_id)
                self._h_line_id = None
            if self._coord_id:
                self.canvas.delete(self._coord_id)
                self._coord_id = None
            self.canvas.delete("step_header")
            self.win.after(CLICK_DELAY_MS, self._finish)
        else:
            self._highlight_step(idx + 1)

    def _finish(self):
        result = list(self.clicks)
        self.win.destroy()
        self.done_callback(result)

    def _cancel(self):
        self.win.destroy()
        self.done_callback(None)


# ---------------------------------------------------------------------------
# Interactive draw window (freehand drawing mode)
# ---------------------------------------------------------------------------


class DrawWindow:
    """Full-screen overlay for freehand drawing mode."""

    def __init__(self, image: Image.Image, done_callback) -> None:
        self.image = image
        self.done_callback = done_callback
        self._points: list[tuple[int, int]] = []
        self._drawing = False
        self._tk_image = None

        self.win = tk.Toplevel(_root)
        self.win.attributes("-fullscreen", True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="black")
        self.win.title("Z-Score Toolbox — Draw Mode")

        # --- Main canvas with darkened screenshot ---
        darkened = ImageEnhance.Brightness(image).enhance(OVERLAY_BRIGHTNESS)
        self._tk_image = ImageTk.PhotoImage(darkened)

        self.canvas = tk.Canvas(
            self.win,
            width=image.width,
            height=image.height,
            highlightthickness=0,
            cursor="crosshair",
            bg="black",
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_image(0, 0, anchor="nw", image=self._tk_image)

        # --- Instruction text centered at top ---
        self.canvas.create_text(
            image.width // 2, 30,
            text="Hold left mouse button and trace the data line  |  ESC = Cancel",
            fill="#00bfff", font=("Segoe UI", 14, "bold"),
            anchor="center",
        )

        # --- ESC hint at bottom center ---
        self.canvas.create_text(
            image.width // 2, image.height - 30,
            text="Press ESC to cancel",
            fill="#888888", font=("Segoe UI", 12),
            anchor="s",
        )

        # --- Warning label (hidden until needed) ---
        self._warning_id = None

        # --- Bindings ---
        self.win.bind("<Escape>", lambda _: self._cancel())
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

    # ----- drawing interaction -----

    def _on_press(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._drawing = True
        self._points = [(event.x, event.y)]
        # Clear previous warning if any
        if self._warning_id:
            self.canvas.delete(self._warning_id)
            self._warning_id = None

    def _on_motion(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        if not self._drawing:
            return
        prev = self._points[-1]
        self._points.append((event.x, event.y))
        self.canvas.create_line(
            prev[0], prev[1], event.x, event.y,
            fill="#00bfff", width=2,
        )

    def _on_release(self, event: tk.Event) -> None:  # type: ignore[type-arg]
        self._drawing = False
        if len(self._points) < 10:
            self._warning_id = self.canvas.create_text(
                self.image.width // 2, self.image.height // 2,
                text="Line too short \u2014 draw a longer line",
                fill="#ff5252", font=("Segoe UI", 14, "bold"),
                anchor="center",
            )
            self._points = []
        else:
            self.win.after(200, self._finish)

    # ----- finish & cancel -----

    def _finish(self):
        from .calculator import compute_zscore_from_points  # noqa: F401

        ys = [p[1] for p in self._points]
        mean_y = sum(ys) / len(ys)
        sd_y = (sum((y - mean_y) ** 2 for y in ys) / len(ys)) ** 0.5

        lines = [
            (mean_y, "#00bfff", "Mean"),
            (mean_y - 1 * sd_y, "#00e676", "+1 SD"),
            (mean_y + 1 * sd_y, "#ff5252", "-1 SD"),
            (mean_y - 2 * sd_y, "#66ff99", "+2 SD"),
            (mean_y + 2 * sd_y, "#ff8888", "-2 SD"),
        ]

        cx = self.image.width // 2
        for y_pos, color, label_text in lines:
            self.canvas.create_line(
                0, y_pos, self.image.width, y_pos,
                fill=color, width=2,
            )
            text = f"{label_text}  (Y={int(y_pos)})"
            text_width = len(text) * 7
            pad_x = 10
            half_w = text_width // 2 + pad_x
            self.canvas.create_rectangle(
                cx - half_w, y_pos - 11, cx + half_w, y_pos + 11,
                fill="#111122", outline=color, width=1,
            )
            self.canvas.create_text(
                cx, y_pos,
                text=text,
                fill=color, font=("Segoe UI", 10, "bold"), anchor="center",
            )

        self.win.after(800, self._close)

    def _close(self):
        points = list(self._points)
        self.win.destroy()
        self.done_callback(points)

    def _cancel(self):
        self.win.destroy()
        self.done_callback(None)


# ---------------------------------------------------------------------------
# CSV data mode dialog
# ---------------------------------------------------------------------------

def choose_csv_file() -> Path | None:
    """Ask the user to choose a CSV file for data mode."""
    selected = filedialog.askopenfilename(
        parent=_root,
        title="Select CSV file",
        filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
    )
    return Path(selected) if selected else None


def show_csv_input_dialog(
    file_path: Path,
    headers: list[str],
    done_callback: Callable[[CsvInputOptions | None], None],
) -> None:
    """Collect CSV mode options in a compact modal dialog."""
    popup = tk.Toplevel(_root)
    popup.title("Data Z-Score from CSV")
    popup.configure(bg=BG_COLOR)
    popup.resizable(False, False)
    popup.attributes("-topmost", True)

    body = tk.Frame(popup, bg=BG_COLOR, padx=18, pady=16)
    body.pack(fill="both", expand=True)

    tk.Label(
        body,
        text="Data Z-Score",
        bg=BG_COLOR,
        fg="#aaaacc",
        font=("Segoe UI", 13, "bold"),
    ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

    tk.Label(
        body,
        text=file_path.name,
        bg=BG_COLOR,
        fg="#cccccc",
        font=("Segoe UI", 9),
    ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 12))

    value_var = tk.StringVar(value=headers[-1] if headers else "")
    lookback_var = tk.StringVar(value="100")
    symbol_var = tk.StringVar(value="unknown")
    timeframe_var = tk.StringVar(value="1D")
    type_var = tk.StringVar(value="price_zscore")
    sign_var = tk.StringVar(value="high_is_expensive")
    notes_var = tk.StringVar(value="")
    screenshot_var = tk.BooleanVar(value=True)

    label_style = dict(bg=BG_COLOR, fg="#aaaacc", font=("Segoe UI", 9))
    entry_style = dict(bg="#111122", fg="white", insertbackground="white",
                       relief="flat", width=28)

    def _label(row: int, text: str) -> None:
        tk.Label(body, text=text, **label_style).grid(
            row=row, column=0, sticky="w", pady=4, padx=(0, 10)
        )

    _label(2, "Value column")
    tk.OptionMenu(body, value_var, *headers).grid(row=2, column=1, sticky="ew", pady=4)

    fields = [
        ("Lookback", lookback_var),
        ("Symbol", symbol_var),
        ("Timeframe", timeframe_var),
        ("Measurement type", type_var),
        ("Sign policy", sign_var),
        ("Notes", notes_var),
    ]
    for offset, (label, variable) in enumerate(fields, start=3):
        _label(offset, label)
        tk.Entry(body, textvariable=variable, **entry_style).grid(
            row=offset, column=1, sticky="ew", pady=4
        )

    tk.Checkbutton(
        body,
        text="Save screenshot with result",
        variable=screenshot_var,
        bg=BG_COLOR,
        fg="#cccccc",
        selectcolor="#111122",
        activebackground=BG_COLOR,
        activeforeground="#ffffff",
        font=("Segoe UI", 9),
    ).grid(row=9, column=0, columnspan=2, sticky="w", pady=(8, 4))

    error_var = tk.StringVar(value="")
    tk.Label(
        body,
        textvariable=error_var,
        bg=BG_COLOR,
        fg="#ff5252",
        font=("Segoe UI", 9),
        wraplength=320,
    ).grid(row=10, column=0, columnspan=2, sticky="w")

    btn_frame = tk.Frame(body, bg=BG_COLOR)
    btn_frame.grid(row=11, column=0, columnspan=2, sticky="e", pady=(12, 0))

    btn_style = dict(
        bg=BTN_COLOR, fg="white", font=("Segoe UI", 10),
        relief="flat", padx=12, pady=6, cursor="hand2",
    )

    def _cancel() -> None:
        popup.destroy()
        done_callback(None)

    def _run() -> None:
        try:
            lookback = int(lookback_var.get().strip())
        except ValueError:
            error_var.set("Lookback must be an integer.")
            return
        if lookback < 2:
            error_var.set("Lookback must be at least 2 rows.")
            return
        popup.destroy()
        done_callback(
            CsvInputOptions(
                file_path=file_path,
                value_column=value_var.get().strip(),
                lookback=lookback,
                symbol=symbol_var.get().strip() or "unknown",
                timeframe=timeframe_var.get().strip() or "unknown",
                measurement_type=type_var.get().strip() or "price_zscore",
                sign_policy=sign_var.get().strip() or "custom",
                notes=notes_var.get().strip(),
                save_screenshot=bool(screenshot_var.get()),
            )
        )

    tk.Button(btn_frame, text="Cancel", command=_cancel, **btn_style).pack(
        side="left", padx=4
    )
    tk.Button(btn_frame, text="Calculate", command=_run, **btn_style).pack(
        side="left", padx=4
    )

    popup.protocol("WM_DELETE_WINDOW", _cancel)
    _center_popup(popup)
    popup.grab_set()


# ---------------------------------------------------------------------------
# Result and error popups
# ---------------------------------------------------------------------------

def _center_popup(popup: tk.Toplevel) -> None:
    popup.update_idletasks()
    w, h = popup.winfo_width(), popup.winfo_height()
    sw, sh = popup.winfo_screenwidth(), popup.winfo_screenheight()
    popup.geometry(f"+{(sw - w)//2}+{(sh - h)//2}")


def show_result(
    z: float,
    measure_again_callback=None,
    details: list[str] | None = None,
    status: str | None = None,
) -> None:
    """Display the calculated Z-score in a centered popup with gauge and actions."""
    popup = tk.Toplevel(_root)
    popup.title("Z-Score Result")
    popup.configure(bg=BG_COLOR)
    popup.resizable(False, False)
    popup.attributes("-topmost", True)

    if z > 0:
        direction, color = "above the Mean", "#00e676"
    elif z < 0:
        direction, color = "below the Mean", "#ff5252"
    else:
        direction, color = "at the Mean", "#00bfff"

    arrow = "\u2191" if z > 0 else ("\u2193" if z < 0 else "=")

    # Header
    tk.Label(popup, text="Z-Score", bg=BG_COLOR, fg="#aaaacc",
             font=("Segoe UI", 11)).pack(pady=(18, 2))

    # Large Z value
    tk.Label(popup, text=f"{z:+.3f}", bg=BG_COLOR, fg=color,
             font=("Segoe UI", 36, "bold")).pack(padx=40)

    # Direction label
    tk.Label(popup, text=f"{arrow} {direction}", bg=BG_COLOR, fg="#cccccc",
             font=("Segoe UI", 10)).pack(pady=(2, 10))

    if details:
        tk.Label(
            popup,
            text="\n".join(details),
            bg=BG_COLOR,
            fg="#aaaacc",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=320,
        ).pack(padx=24, pady=(0, 10), anchor="w")

    if status:
        tk.Label(
            popup,
            text=status,
            bg=BG_COLOR,
            fg="#00bfff",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=320,
        ).pack(padx=24, pady=(0, 10), anchor="w")

    # --- Visual gauge bar (-3 to +3) ---
    gauge_frame = tk.Frame(popup, bg=BG_COLOR)
    gauge_frame.pack(padx=20, pady=(0, 10))

    gauge_w, gauge_h = 280, 24
    gauge = tk.Canvas(gauge_frame, width=gauge_w, height=gauge_h,
                      bg=BG_COLOR, highlightthickness=0)
    gauge.pack()

    # Gauge track
    track_y = gauge_h // 2
    gauge.create_line(10, track_y, gauge_w - 10, track_y, fill="#333355", width=4)

    # Tick marks at -3, -2, -1, 0, 1, 2, 3
    usable = gauge_w - 20
    for tick in range(-3, 4):
        tx = 10 + (tick + 3) / 6 * usable
        tick_color = "#666688" if tick != 0 else "#aaaacc"
        gauge.create_line(tx, track_y - 6, tx, track_y + 6, fill=tick_color, width=1)
        gauge.create_text(tx, track_y + 12, text=str(tick), fill="#666688",
                          font=("Segoe UI", 7), anchor="n")

    # Marker position (clamp to -3..+3 range for display)
    clamped = max(-3.0, min(3.0, z))
    mx = 10 + (clamped + 3) / 6 * usable
    gauge.create_oval(mx - 6, track_y - 6, mx + 6, track_y + 6,
                      fill=color, outline="white", width=1)

    # --- Button row ---
    btn_frame = tk.Frame(popup, bg=BG_COLOR)
    btn_frame.pack(pady=(4, 16))

    btn_style = dict(
        bg=BTN_COLOR, fg="white", font=("Segoe UI", 10),
        relief="flat", padx=12, pady=6, cursor="hand2",
    )

    def _copy():
        popup.clipboard_clear()
        popup.clipboard_append(f"{z:+.3f}")

    tk.Button(btn_frame, text="Copy", command=_copy, **btn_style).pack(
        side="left", padx=4)

    if measure_again_callback:
        def _again():
            popup.destroy()
            measure_again_callback()

        tk.Button(btn_frame, text="Measure again", command=_again,
                  **btn_style).pack(side="left", padx=4)

    tk.Button(btn_frame, text="OK", command=popup.destroy,
              **btn_style).pack(side="left", padx=4)

    _center_popup(popup)

    # Close popup when it loses focus
    popup.bind("<FocusOut>", lambda e: popup.destroy())
    popup.bind("<Button-1>", lambda e: popup.destroy() if e.widget == popup else None)


def show_error(msg: str) -> None:
    """Display an error message in a centered popup."""
    popup = tk.Toplevel(_root)
    popup.title("Error")
    popup.configure(bg=BG_COLOR)
    popup.attributes("-topmost", True)
    tk.Label(popup, text=msg, bg=BG_COLOR, fg="#ff5252",
             font=("Segoe UI", 11), padx=20, pady=20, wraplength=350).pack()
    tk.Button(popup, text="OK", command=popup.destroy,
              bg=BTN_COLOR, fg="white", font=("Segoe UI", 10),
              relief="flat", padx=20, pady=6).pack(pady=(0, 16))
    _center_popup(popup)
