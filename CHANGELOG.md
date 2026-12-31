# Changelog

## v1.0.9 — 2026-12-31

- Replaces v1.0.8, which was published without a download

- New: **Data Z-Score from CSV** in the tray menu (value column, rolling lookback, symbol, timeframe, notes)
- New: measurement history in `Documents\ZScoreToolboxHistory`, one `measurements.csv` per day; **Open History Folder** in the tray menu
- **Privacy note:** click and draw measurements now save the full screenshot to that local folder. Nothing is uploaded
- Click mode rejects SD marks placed on the wrong side of the mean
- CSV numbers accept `1,234.56` and `1.234,56`
- Fixed: error popup after a failed screenshot

## v1.0.7 — 2026-03-22

- Result popup closes on focus loss
- ESC works immediately without first click
- Tray icon toggles between click and draw mode
- +2 SD / -2 SD added to click mode for more accurate measurement
- Draw mode is now the default action

## v1.0.6 — 2026-03-22

- Draw Mode: freehand trace → automatic Mean/SD/Z-Score
- Ctrl+Alt+D hotkey for draw mode
- numpy dependency added

## v1.0.4 — 2026-03-22

- Cursor now shows step label instead of Y-coordinate
- Security audit workflow (Bandit + pip-audit)
- SECURITY.md added
- Full code audit and type hints

## v1.0.3 — 2026-03-22

- Global hotkey Ctrl+Alt+S
- Result labels centered with dark background

## v1.0.2 — 2026-03-22

- Fixed GitHub Actions build pipeline
- Auto-generated app icon via generate_icon.py

## v1.0.1 — 2026-03-22

- Fixed GitHub Actions workflow (python vs py)
- Pillow and mss added to workflow install step

## v1.0.0 — 2026-03-22

- Initial release
- System tray tool with 4-click Z-score measurement
- Dark overlay with step-by-step panel
- Result popup with gauge, copy and measure-again buttons
- Thread-safe Tkinter architecture
