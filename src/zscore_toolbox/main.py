"""Entry point: system tray icon and measurement workflow."""

import os
import threading
from pathlib import Path

import keyboard
from PIL import Image, ImageDraw
import pystray

from zscore_toolbox.calculator import compute_zscore, compute_zscore_from_points
from zscore_toolbox.capture import take_screenshot
from zscore_toolbox.data_engine import (
    DataValidationError,
    compute_data_zscore,
    read_csv_headers,
)
from zscore_toolbox.history import DEFAULT_HISTORY_ROOT, save_measurement
from zscore_toolbox.ui import (
    ClickWindow,
    CsvInputOptions,
    DrawWindow,
    choose_csv_file,
    destroy_root,
    run_in_tk,
    show_csv_input_dialog,
    show_error,
    show_result,
    tk_mainloop,
)

# ---------------------------------------------------------------------------
# Global state for tray menu updates
# ---------------------------------------------------------------------------

_tray: pystray.Icon | None = None
_last_result: str = "—"
_active_mode: str = "draw"  # "click" or "draw"


def _rebuild_menu() -> None:
    """Rebuild the tray menu to reflect updated state."""
    if _tray is None:
        return
    is_draw = _active_mode == "draw"
    toggle_label = "Switch to Click Mode" if is_draw else "Switch to Draw Mode"
    _tray.menu = pystray.Menu(
        pystray.MenuItem("Draw Z-Score  (Ctrl+Alt+D)", _on_draw,
                         default=is_draw),
        pystray.MenuItem("Measure Z-Score  (Ctrl+Alt+S)", _on_measure,
                         default=not is_draw),
        pystray.MenuItem("Data Z-Score from CSV", _on_data),
        pystray.MenuItem("Open History Folder", _on_open_history),
        pystray.MenuItem(toggle_label, _on_toggle_mode),
        pystray.MenuItem(f"Last result: {_last_result}", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", _on_quit),
    )
    _tray.update_menu()


# ---------------------------------------------------------------------------
# Measurement workflow
# ---------------------------------------------------------------------------


def _interpret_zscore(z: float, sign_policy: str) -> str:
    """Return a compact interpretation label for a Z-score."""
    if -1 <= z <= 1:
        return "neutral"
    if sign_policy == "low_is_expensive":
        return "overheated" if z < -1 else "undervalued"
    if sign_policy == "high_is_expensive":
        return "overheated" if z > 1 else "undervalued"
    return "above_range" if z > 1 else "below_range"


def _save_history_row(
    row: dict,
    screenshot: Image.Image | None,
    source_file: Path | None = None,
) -> str:
    """Persist a measurement and return a status message for the popup."""
    try:
        saved = save_measurement(
            row,
            screenshot=screenshot,
            source_file=source_file,
            copy_source=source_file is not None,
        )
    except OSError as e:
        # A full disk or a locked CSV must not hide the measured value.
        return f"Not saved to history: {e}"
    return f"Saved: {saved.csv_path}"


def _on_clicks_done(clicks, screenshot: Image.Image | None = None) -> None:
    """Handle the result of the ClickWindow — runs on the Tkinter main thread."""
    global _last_result
    if clicks is None:
        return
    try:
        (_, y_plus2sd), (_, y_plus1sd), (_, y_mean), (_, y_minus1sd), (_, y_minus2sd), (_, y_point) = clicks
        z = compute_zscore(y_mean, y_plus1sd, y_minus1sd, y_point,
                           y_plus2sd=y_plus2sd, y_minus2sd=y_minus2sd)
        sd_pixels = (
            (y_mean - y_plus1sd)
            + (y_minus1sd - y_mean)
            + ((y_mean - y_plus2sd) / 2)
            + ((y_minus2sd - y_mean) / 2)
        ) / 4
        status = _save_history_row(
            {
                "mode": "click",
                "symbol": "unknown",
                "timeframe": "unknown",
                "measurement_type": "visual_click_zscore",
                "z_score": f"{z:.3f}",
                "mean": f"{y_mean:.3f}",
                "standard_deviation": f"{sd_pixels:.3f}",
                "current_value": f"{y_point:.3f}",
                "sign_policy": "visual_y_inverted",
                "interpretation": "above_mean" if z > 0 else "below_mean" if z < 0 else "neutral",
            },
            screenshot,
        )
        _last_result = f"{z:+.3f}"
        _rebuild_menu()
        show_result(
            z,
            measure_again_callback=lambda: run_in_tk(start_measurement),
            status=status,
        )
    except ValueError as e:
        show_error(str(e))
    except Exception as e:
        show_error(f"Unexpected error:\n{e}")


def start_measurement() -> None:
    """Take a screenshot in a background thread, then open the ClickWindow."""
    def _worker():
        try:
            img = take_screenshot()
        except Exception as e:
            msg = f"Screenshot failed:\n{e}"
            run_in_tk(lambda msg=msg: show_error(msg))
            return
        run_in_tk(lambda: ClickWindow(img, lambda clicks: _on_clicks_done(clicks, img)))

    threading.Thread(target=_worker, daemon=True).start()


# ---------------------------------------------------------------------------
# Draw measurement workflow
# ---------------------------------------------------------------------------


def _on_draw_done(points, screenshot: Image.Image | None = None) -> None:
    """Handle the result of the DrawWindow — runs on the Tkinter main thread."""
    global _last_result
    if points is None:
        return
    try:
        y_values = [p[1] for p in points]
        z, mean_y, sd_y = compute_zscore_from_points(y_values)
        status = _save_history_row(
            {
                "mode": "draw",
                "symbol": "unknown",
                "timeframe": "unknown",
                "measurement_type": "visual_draw_zscore",
                "z_score": f"{z:.3f}",
                "mean": f"{mean_y:.3f}",
                "standard_deviation": f"{sd_y:.3f}",
                "current_value": f"{y_values[-1]:.3f}",
                "lookback": len(y_values),
                "sign_policy": "visual_y_inverted",
                "interpretation": "above_mean" if z > 0 else "below_mean" if z < 0 else "neutral",
            },
            screenshot,
        )
        _last_result = f"{z:+.3f}"
        _rebuild_menu()
        show_result(
            z,
            measure_again_callback=lambda: run_in_tk(start_draw_measurement),
            status=status,
        )
    except ValueError as e:
        show_error(str(e))


def start_draw_measurement() -> None:
    """Take a screenshot in a background thread, then open the DrawWindow."""
    def _worker():
        try:
            img = take_screenshot()
        except Exception as e:
            msg = f"Screenshot failed:\n{e}"
            run_in_tk(lambda msg=msg: show_error(msg))
            return
        run_in_tk(lambda: DrawWindow(img, lambda points: _on_draw_done(points, img)))

    threading.Thread(target=_worker, daemon=True).start()


# ---------------------------------------------------------------------------
# CSV data measurement workflow
# ---------------------------------------------------------------------------


def start_data_measurement() -> None:
    """Open CSV selection and collect options on the Tkinter main thread."""
    file_path = choose_csv_file()
    if file_path is None:
        return
    try:
        headers = read_csv_headers(file_path)
    except (OSError, DataValidationError) as e:
        show_error(str(e))
        return
    show_csv_input_dialog(file_path, headers, _on_csv_options_done)


def _on_csv_options_done(options: CsvInputOptions | None) -> None:
    """Handle confirmed CSV mode options."""
    if options is None:
        return

    def _worker():
        try:
            result = compute_data_zscore(
                options.file_path,
                options.value_column,
                options.lookback,
            )
            screenshot = take_screenshot() if options.save_screenshot else None
            interpretation = _interpret_zscore(result.z_score, options.sign_policy)
            status = _save_history_row(
                {
                    "mode": "data",
                    "symbol": options.symbol,
                    "timeframe": options.timeframe,
                    "measurement_type": options.measurement_type,
                    "z_score": f"{result.z_score:.3f}",
                    "mean": f"{result.mean:.6f}",
                    "standard_deviation": f"{result.standard_deviation:.6f}",
                    "current_value": f"{result.current_value:.6f}",
                    "lookback": result.lookback,
                    "sign_policy": options.sign_policy,
                    "interpretation": interpretation,
                    "notes": options.notes,
                },
                screenshot,
                source_file=options.file_path,
            )
        except (OSError, DataValidationError, ValueError) as e:
            msg = str(e)
            run_in_tk(lambda msg=msg: show_error(msg))
            return
        except Exception as e:
            msg = f"Unexpected error:\n{e}"
            run_in_tk(lambda msg=msg: show_error(msg))
            return

        def _show_result():
            global _last_result
            _last_result = f"{result.z_score:+.3f}"
            _rebuild_menu()
            show_result(
                result.z_score,
                measure_again_callback=lambda: run_in_tk(start_data_measurement),
                details=[
                    f"{options.symbol} {options.timeframe}",
                    f"Column: {result.value_column}",
                    f"Lookback: {result.lookback} rows",
                    f"Interpretation: {interpretation}",
                ],
                status=status,
            )

        run_in_tk(_show_result)

    threading.Thread(target=_worker, daemon=True).start()


# ---------------------------------------------------------------------------
# Tray icon
# ---------------------------------------------------------------------------

_ICON_PATH = Path(__file__).resolve().parent.parent.parent / "assets" / "icon.ico"
_FALLBACK_ICON_SIZE = 64
_FALLBACK_ICON_MARGIN = 10


def _create_tray_icon() -> Image.Image:
    """Load icon.ico if it exists, otherwise generate a simple fallback."""
    if _ICON_PATH.exists():
        try:
            img = Image.open(_ICON_PATH)
            img.load()
            return img
        except Exception:
            pass  # fall through to generated icon

    # Fallback: draw a simple Z icon
    size = _FALLBACK_ICON_SIZE
    img = Image.new("RGBA", (size, size), (26, 26, 46, 255))
    draw = ImageDraw.Draw(img)
    m = _FALLBACK_ICON_MARGIN
    draw.line([(m, m), (size - m, m)], fill="#00bfff", width=5)
    draw.line([(size - m, m), (m, size - m)], fill="#00bfff", width=5)
    draw.line([(m, size - m), (size - m, size - m)], fill="#00bfff", width=5)
    return img


def _on_measure(icon, item) -> None:
    run_in_tk(start_measurement)


def _on_draw(icon, item) -> None:
    run_in_tk(start_draw_measurement)


def _on_data(icon, item) -> None:
    run_in_tk(start_data_measurement)


def _on_toggle_mode(icon, item) -> None:
    global _active_mode
    _active_mode = "click" if _active_mode == "draw" else "draw"
    _rebuild_menu()


def _on_quit(icon, item) -> None:
    icon.stop()
    destroy_root()


def _on_open_history(icon, item) -> None:
    DEFAULT_HISTORY_ROOT.mkdir(parents=True, exist_ok=True)
    os.startfile(DEFAULT_HISTORY_ROOT)  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    global _tray

    # Tkinter runs on a dedicated non-daemon thread so the process stays alive
    tk_thread = threading.Thread(target=tk_mainloop, daemon=False)
    tk_thread.start()

    icon_image = _create_tray_icon()
    menu = pystray.Menu(
        pystray.MenuItem("Draw Z-Score  (Ctrl+Alt+D)", _on_draw, default=True),
        pystray.MenuItem("Measure Z-Score  (Ctrl+Alt+S)", _on_measure, default=False),
        pystray.MenuItem("Data Z-Score from CSV", _on_data),
        pystray.MenuItem("Open History Folder", _on_open_history),
        pystray.MenuItem("Switch to Click Mode", _on_toggle_mode),
        pystray.MenuItem(f"Last result: {_last_result}", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", _on_quit),
    )
    _tray = pystray.Icon(
        "ZScoreToolbox",
        icon_image,
        "ZScore Toolbox \u2014 Ctrl+Alt+D: Draw | Ctrl+Alt+S: Click",
        menu,
    )

    def _hotkey_listener():
        keyboard.add_hotkey('ctrl+alt+s', lambda: run_in_tk(start_measurement))
        keyboard.add_hotkey('ctrl+alt+d', lambda: run_in_tk(start_draw_measurement))
        keyboard.wait()

    threading.Thread(target=_hotkey_listener, daemon=True).start()

    _tray.run()


if __name__ == "__main__":
    main()
