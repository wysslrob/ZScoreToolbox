# Data-First Z-Score Engine

## Purpose

The current ZScoreToolbox is a fast visual measurement tool: it captures the screen, lets the user calibrate mean and standard-deviation lines, and returns a Z-score from pixel coordinates.

The next useful expansion is a data-first engine that calculates Z-scores from structured time-series data while preserving the current screenshot workflow. The goal is not to replace the visual tool, but to make measurements reproducible, inspectable, and exportable.

## Core Idea

Every Z-score measurement should produce two linked artifacts:

- a structured CSV history row for analysis and backtesting
- a screenshot artifact for visual auditability

Both artifacts should be stored in one local history folder, ordered by date. This creates a lightweight research log that connects chart context, raw data, parameters, and the final Z-score.

## Proposed History Layout

Default root:

```text
ZScoreToolboxHistory/
  2026/
    2026-05/
      2026-05-18/
        measurements.csv
        screenshots/
          20260518-231455_BTC-USD_1D_price-zscore.png
          20260518-232104_SOL-USD_1D_draw-mode.png
        inputs/
          20260518-231455_BTC-USD_1D_source.csv
        metadata/
          20260518-231455_BTC-USD_1D_price-zscore.json
```

Rationale:

- date folders keep the history human-readable
- one `measurements.csv` per day stays simple and spreadsheet-friendly
- screenshots remain close to their CSV rows
- optional JSON metadata can store fields that do not fit cleanly into CSV

## CSV Schema

Initial `measurements.csv` columns:

```csv
timestamp,mode,symbol,timeframe,measurement_type,source_file,screenshot_file,z_score,mean,standard_deviation,current_value,lookback,sign_policy,interpretation,notes
```

Field notes:

- `mode`: `click`, `draw`, or `data`
- `measurement_type`: for example `price_zscore`, `sentiment_zscore`, `sharpe_zscore`, `rbs_component`
- `source_file`: optional path to imported CSV used by data mode
- `screenshot_file`: relative path to the screenshot artifact
- `lookback`: rolling window length used by data mode
- `sign_policy`: explicit interpretation such as `high_is_expensive`, `low_is_expensive`, or `custom`
- `interpretation`: human-readable result such as `undervalued`, `neutral`, `overheated`

## Data Mode MVP

The first implementation should support local CSV input only.

Required workflow:

1. User imports a CSV file.
2. User selects the value column.
3. User selects a rolling lookback window.
4. Tool calculates mean, standard deviation, current value, and Z-score.
5. Tool stores the result in the dated history folder.
6. Tool optionally saves a screenshot of the chart or current desktop state.

Minimum supported CSV assumptions:

- one timestamp/date column
- one numeric value column
- ascending time order preferred
- missing values are either rejected or explicitly dropped with a warning

## Calculation Rules

Baseline formula:

```text
z = (current_value - rolling_mean) / rolling_standard_deviation
```

The visual pixel formula uses inverted screen coordinates, but data mode should use the mathematical convention directly. Positive Z means the current value is above its rolling mean.

The interpretation layer must be separate from the calculation layer:

- calculation: numerical Z-score
- sign policy: how this indicator should be read
- interpretation: user-facing valuation or risk label

This avoids mixing price, sentiment, volatility, and risk signals into one implicit rule.

## Screenshot Integration

For click and draw modes, screenshot storage should become automatic after successful measurement.

For data mode, screenshot storage should be optional:

- `Save screenshot with result`: captures the visible chart or desktop at result time
- `CSV only`: stores the numerical result without screenshot

The screenshot filename should include timestamp, symbol, timeframe, and mode. If symbol or timeframe are unknown, use `unknown`.

## UI Additions

Suggested first UI changes:

- `History Folder` tray menu item
- `Data Z-Score from CSV` tray menu item
- result popup button: `Save to History`
- result popup status line: saved path or save error
- small metadata form for symbol, timeframe, measurement type, sign policy, and notes

The metadata form can be intentionally compact. The tool should stay fast.

## Validation

Data mode should reject or warn on:

- empty CSV
- missing selected value column
- fewer rows than selected lookback
- non-numeric values after parsing
- zero or near-zero standard deviation
- duplicate timestamps
- descending timestamps unless user confirms

## Future Extensions

After the CSV MVP works, useful extensions are:

- rolling chart preview
- robust Z-score using median and MAD
- batch calculation for multiple symbols
- daily summary file across all measurements
- export to BacktestRepo-compatible CSV
- integration with AssetTerminal or a future quant dashboard

## Open Decisions

- Should history live in the project folder, the user profile, or a configurable path?
- Should screenshots store the full desktop capture or a cropped region?
- Should imported source CSV files be copied into history or only referenced by path?
- Should measurement history be append-only, or should rows be editable from the UI?
- Should the first implementation include JSON metadata, or keep CSV and screenshots only?

## Recommended First Milestone

Build the history system before the full data engine:

1. Create dated history folders.
2. Save screenshots from click and draw mode.
3. Append measurement rows to daily `measurements.csv`.
4. Add a basic settings constant for history root.
5. Add a small test suite for path generation and CSV append behavior.

This milestone immediately improves auditability and creates the foundation for data-first Z-score calculation.
