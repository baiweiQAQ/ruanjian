# Poly Recorder Portable

This folder is the standalone recorder. Copy this whole folder to another Windows computer and run it there.

The folder is kept source-only by default. Run `.\install.ps1` on each computer to create the local `.venv`; captured data, logs, and packages are generated only after you start recording.

Requirements:

- Python 3.10 or newer.
- Network access to Polymarket public APIs.
- Optional Chainlink Data Streams API credentials for BTC/USD CEX benchmark data.
- Optional proxy if your network requires it.

Build a portable zip to copy to another Windows computer:

```powershell
.\build_portable.ps1
```

On the target computer, unzip the package, open PowerShell in the `zhuaqu` folder, and run `.\install.ps1` once.

Install once:

```powershell
.\install.ps1
```

If `python` is not on PATH, pass the full path:

```powershell
.\install.ps1 -Python "C:\Path\To\python.exe"
```

Record one snapshot:

```powershell
.\run_once.ps1
```

Record continuously:

```powershell
.\run_continuous.ps1 -PollSec 1 -GammaRefreshSec 1
```

Record for one or two months:

```powershell
.\run_long_term.ps1 -Days 60 -PollSec 1 -GammaRefreshSec 1
```

Long-term mode writes one folder per day under `output_daily`, writes logs under `logs`, and creates daily transfer packages under `packages`.

Backfill final winners and settlements for existing captured output:

```powershell
.\backfill_settlements.ps1
```

Use a proxy:

```powershell
.\run_continuous.ps1 -PollSec 1 -GammaRefreshSec 1 -HttpsProxy "http://127.0.0.1:7890"
```

Tune HTTP retry behavior for unstable networks:

```powershell
$env:POLY_HTTP_RETRIES="3"
$env:POLY_HTTP_RETRY_DELAY_SECONDS="0.5"
```

Outputs are written to `output` by default:

```text
output\poly_btc_5m_capture_snapshots.jsonl
output\poly_btc_5m_capture_markets.csv
output\poly_btc_5m_capture_books.csv
output\poly_btc_5m_capture_trades.csv
output\poly_btc_5m_capture_probabilities.csv
output\poly_btc_5m_capture_btc_prices.csv
output\poly_btc_5m_capture_btc_candles.csv
output\poly_btc_5m_capture_btc_kline.html
output\poly_btc_5m_capture_chainlink_btc.csv
output\poly_btc_5m_capture_official_settlement.csv
output\poly_btc_5m_capture_final_settlements.csv
output\poly_btc_5m_capture_execution_status.csv
output\poly_btc_5m_capture_btc_external_prices.csv
```

The probabilities file contains Polymarket Up probability. The markets, books, probabilities, and execution-status files include fee-aware fields using `POLY_TAKER_FEE_RATE`; for BTC crypto markets the default is `0.07`, matching Polymarket's crypto taker feeRate formula `feeRate * price * (1 - price)`. The settlement file stores official market resolution fields exposed by Gamma when available. The final-settlements file writes one row per market after a final winner is available, including `winning_outcome`, `winning_token_id`, `settlement_status`, and `winner_source`; the recorder also rechecks recently ended BTC 5m markets so delayed settlement updates are not missed. The execution-status file records public market tradability state, order-book depth, fee-adjusted pair cost/edge, and capture errors; it is not personal order-fill history. The BTC files contain Coinbase price trend samples, OHLCV candles, and an HTML K-line chart you can open in a browser. If Chainlink Data Streams credentials are configured, the Chainlink file contains BTC/USD benchmark price, bid, ask, spread, and estimated change versus the previous captured Chainlink sample. The external BTC price file combines Coinbase and Chainlink into one row and records the Chainlink-Coinbase difference when both are available.

Override the taker feeRate when recording another category:

```powershell
$env:POLY_TAKER_FEE_RATE="0.03"
```

Chainlink Data Streams REST access requires API credentials and the complete BTC/USD feed ID:

```powershell
$env:POLY_CHAINLINK_STREAMS_API_KEY="..."
$env:POLY_CHAINLINK_STREAMS_API_SECRET="..."
$env:POLY_CHAINLINK_BTC_FEED_ID="0x..."
```

Continuous recording uses fixed-cadence polling. `-GammaRefreshSec 1` refreshes the Gamma displayed Up probability every second; increase it to reduce Gamma API calls.

Change the BTC K-line interval:

```powershell
.\run_once.ps1 -BtcCandleGranularity 300 -BtcCandleLimit 120
```

Advanced direct command:

```powershell
.\.venv\Scripts\python.exe -m poly_recorder record-btc-5m --iterations 1
.\.venv\Scripts\python.exe -m poly_recorder backfill-final-settlements --output-dir output
```

Package captured data for lossless transfer:

```powershell
.\pack_output.ps1
```

Compress one or more captured data folders while preserving directory layout:

```powershell
.\compress_data.ps1
.\compress_data.ps1 -IncludeDailyOutput -IncludeLogs
```

Send the generated `.zip`, `.zip.sha256`, and `.manifest.txt` files together. The SHA256 file verifies that the zip arrived unchanged, and the manifest records every captured file's hash and size.

Do not send environment files or API keys. `pack_output.ps1` only packages captured files from `output`; `compress_data.ps1` packages only the input data/log folders you select.
