# NSE Options IV25 Delta Live Dashboard

Real-time pipeline that reads **25-Delta IV** data for NIFTY and SENSEX from MongoDB and generates interactive static HTML dashboards with zoom/pan controls every 30 seconds via cron.

---

## Project Files

| File | Role |
|---|---|
| `nifty_plot_iv25_live.py` | IV25 dashboard generator for **NIFTY** — reads MongoDB, writes 3-chart HTML every 30s |
| `sensex_plot_iv25_live.py` | Same dashboard generator for **SENSEX** |
| `market_runner_up.sh` | Cron entry-point shell script — starts/manages all processes during market hours |

---

## Architecture Overview

```
MongoDB: IV25_DATA
  IV25_Collection_NIFTY / IV25_Collection_SENSEX
  Fields: datetime, put_25d_iv, call_25d_iv, atm_iv, syn_fut
              │
              ▼
  nifty_plot_iv25_live.py / sensex_plot_iv25_live.py
  ┌──────────────────────────────────────────────┐
  │  Every 30s:                                  │
  │  - Query today's docs from IV25_DATA         │
  │  - Compute derived series:                   │
  │      call − atm, put − atm, put − call       │
  │      call / atm, put / atm, put / call       │
  │  - Serialize to JSON                         │
  │  - Write static HTML (3 Chart.js panels)     │
  │    → daily alias file (overwritten)          │
  │    → datewise archive file                   │
  └──────────────────────────────────────────────┘
              │
              ▼
  /mnt/novel_g/Skew/IV_New/Graph Real/SkewResidual_delta/
  IV25_NIFTY_daily.html
  IV25_NIFTY_2026-04-28.html
  IV25_SENSEX_daily.html
  IV25_SENSEX_2026-04-28.html
```

---

## Cron Setup (`market_runner_up.sh`)

The shell script is triggered by cron every minute, **Mon–Fri, 09:00–15:31 IST**.

```
BASE = /home/report/devstudio/Prashant/skew_delta
PYTHON = $BASE/skew/bin/python
```

| Script | Schedule | Guard |
|---|---|---|
| `mongo_try.py` | Once at **09:16–09:17** | `pgrep` — skip if already running |
| `sensex_plot_iv25_live.py` | Every minute 09:00–15:31 | `pgrep` — skip if already running |
| `nifty_plot_iv25_live.py` | Every minute 09:00–15:31 | `pgrep` — skip if already running |

Hard cutoff: `[ "$NOW" -gt 1531 ] && exit 0` prevents stale cron fires after market close.

All output appended to `$BASE/cron.log`.

---

## Pipeline Steps in Detail

### Step 1 — Data Fetch
Each run queries today's documents from `IV25_DATA.IV25_Collection_{INSTRUMENT}` filtered by `date = today`. Fields fetched: `datetime`, `put_25d_iv`, `call_25d_iv`, `atm_iv`, `syn_fut`. Rows with any null/NaN field are dropped.

### Step 2 — Derived Series Computation
Six additional series are computed per row:

| Field | Formula | Description |
|---|---|---|
| `call_minus_atm` | `call_25d_iv − atm_iv` | Call IV premium over ATM |
| `put_minus_atm` | `put_25d_iv − atm_iv` | Put IV premium over ATM |
| `put_minus_call` | `put_25d_iv − call_25d_iv` | Put vs Call spread |
| `call_div_atm` | `call_25d_iv / atm_iv` | Call IV relative to ATM |
| `put_div_atm` | `put_25d_iv / atm_iv` | Put IV relative to ATM |
| `put_div_call` | `put_25d_iv / call_25d_iv` | Put/Call IV ratio |

### Step 3 — HTML Dashboard Generation
Writes a static HTML page with **3 interactive Chart.js panels**:

| Chart | Left Axis Series | Right Axis |
|---|---|---|
| Chart 1 | `put_25d_iv` (purple), `call_25d_iv` (green), `atm_iv` (yellow) | `SYN_FUT` (red) |
| Chart 2 | `call−atm` (green), `put−atm` (purple), `put−call` (cyan) | `SYN_FUT` (red) |
| Chart 3 | `call/atm` (green), `put/atm` (purple), `put/call` (cyan) | `SYN_FUT` (red) |

The **latest data point** on every series is highlighted with an orange dot.

### Step 4 — Dual File Write
Two files are written per run:
- `IV25_{instrument}_daily.html` — overwritten every 30s, always shows latest data
- `IV25_{instrument}_{YYYY-MM-DD}.html` — datewise archive, one per day

---

## Interactive Chart Features

Each chart has its own independent **Select Zoom** and **Pan** mode, controlled by an overlay canvas layered on top of the Chart.js canvas:

| Control | Action |
|---|---|
| **Select Zoom** (default) | Click-drag to draw a rubber-band box; releases to zoom into that region |
| **Pan** | Click-drag to slide the visible window |
| **Reset** | Restores original full-day axis limits |

The overlay handles `mousedown / mousemove / mouseup` events and translates CSS pixel positions to chart data values via `getValueForPixel()` with proper DPI scaling. Normal scroll is passed through for page scrolling.

---

## MongoDB Schema

**Source collection** — `IV25_DATA.IV25_Collection_{INSTRUMENT}`:

| Field | Type | Description |
|---|---|---|
| `datetime` | string / datetime | Timestamp of the record |
| `date` | string `YYYY-MM-DD` | Date key for today's filter |
| `put_25d_iv` | float | 25-Delta put implied volatility |
| `call_25d_iv` | float | 25-Delta call implied volatility |
| `atm_iv` | float | ATM (50-Delta) implied volatility |
| `syn_fut` | float | Synthetic futures price |

---

## Output Files

```
/mnt/novel_g/Skew/IV_New/Graph Real/SkewResidual_delta/
├── IV25_NIFTY_daily.html            ← overwritten every 30s
├── IV25_NIFTY_2026-04-28.html       ← datewise archive
├── IV25_SENSEX_daily.html
└── IV25_SENSEX_2026-04-28.html
```

---

## Usage

### Via cron (production)
The `market_runner_up.sh` script manages everything. Add to crontab:

```bash
* 9-15 * * 1-5 /home/report/devstudio/Prashant/skew_delta/market_runner_up.sh
```

### Manual run
```bash
# NIFTY dashboard
python nifty_plot_iv25_live.py

# SENSEX dashboard
python sensex_plot_iv25_live.py
```

Both scripts run continuously until **18:30 IST** then exit automatically.

---

## Configuration

| Parameter | Value |
|---|---|
| MongoDB URI | `mongodb://135.0.57.156:27017` |
| MongoDB DB | `IV25_DATA` |
| Output path | `/mnt/novel_g/Skew/IV_New/Graph Real/SkewResidual_delta` |
| Loop interval | 30 seconds |
| Market exit time | 18:30 IST |
| Cron cutoff | 15:31 IST |

---

## Prerequisites

```bash
pip install pymongo
```

- Python 3.9+
- MongoDB reachable at `135.0.57.156:27017`
- NAS mount available: `/mnt/novel_g`
- `IV25_DATA` collections populated by upstream `mongo_try.py`
