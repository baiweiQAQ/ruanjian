# Poly Recorder

`poly_recorder` is the standalone public-data recording program extracted from the trading toolkit.

It only reads public APIs:

- Polymarket Gamma API for BTC 5-minute market discovery.
- Polymarket CLOB REST API for order books.
- Polymarket Data API for recent trades.
- Chainlink Data Streams API for BTC/USD CEX benchmark price, if credentials are configured.

It does not run strategies, does not submit orders, and does not use wallet credentials.

## Copy To Another Computer

Build a portable zip:

```powershell
.\build_portable.ps1
```

Copy the generated zip from `dist` to the target computer and unzip it. The target computer only needs Python 3.10 or newer.

Open PowerShell inside that folder and run:

```powershell
.\install.ps1
```

## Run

```powershell
.\run_once.ps1
```

Continuous recording:

```powershell
.\run_continuous.ps1 -PollSec 1 -GammaRefreshSec 1
```

Backfill final winners and settlements for existing captured output:

```powershell
.\backfill_settlements.ps1
```

Compress captured data:

```powershell
.\compress_data.ps1
.\compress_data.ps1 -IncludeDailyOutput -IncludeLogs
```

Resolve one CLOB condition:

```powershell
.\.venv\Scripts\python.exe -m poly_recorder market-info `
  --condition-id 0x38c165b0aacfed01d24e23fc1d232af88409cf57257c5e0820888980d9ed6a79
```

Advanced backfill command:

```powershell
.\.venv\Scripts\python.exe -m poly_recorder backfill-final-settlements --output-dir output
```

## Outputs

By default the program writes to `output` under the folder where you start it:

```text
poly_btc_5m_capture_snapshots.jsonl
poly_btc_5m_capture_markets.csv
poly_btc_5m_capture_books.csv
poly_btc_5m_capture_trades.csv
poly_btc_5m_capture_probabilities.csv
poly_btc_5m_capture_btc_prices.csv
poly_btc_5m_capture_btc_candles.csv
poly_btc_5m_capture_btc_kline.html
poly_btc_5m_capture_chainlink_btc.csv
poly_btc_5m_capture_official_settlement.csv
poly_btc_5m_capture_final_settlements.csv
poly_btc_5m_capture_execution_status.csv
poly_btc_5m_capture_btc_external_prices.csv
```

Use `--output-dir` and `--prefix` to change that.

The probabilities file contains Polymarket Up probability. The markets, books, probabilities, and execution-status files include fee-aware fields using `POLY_TAKER_FEE_RATE`; for BTC crypto markets the default is `0.07`, matching Polymarket's crypto taker feeRate formula `feeRate * price * (1 - price)`. The settlement file stores official market resolution fields exposed by Gamma when available. The final-settlements file writes one row per market after a final winner is available, including `winning_outcome`, `winning_token_id`, `settlement_status`, and `winner_source`; the recorder also rechecks recently ended BTC 5m markets so delayed settlement updates are not missed. The execution-status file records public market tradability state, order-book depth, fee-adjusted pair cost/edge, and capture errors; it is not personal order-fill history. The BTC files contain Coinbase price trend samples, OHLCV candles, and an HTML K-line chart you can open in a browser. If Chainlink Data Streams credentials are configured, the Chainlink file contains BTC/USD benchmark price, bid, ask, spread, and estimated change versus the previous captured Chainlink sample. The external BTC price file combines Coinbase and Chainlink into one row and records the Chainlink-Coinbase difference when both are available.

Override the taker feeRate when recording another category:

```powershell
$env:POLY_TAKER_FEE_RATE="0.03"
```

Continuous recording uses fixed-cadence polling. `-GammaRefreshSec 1` refreshes the Gamma displayed Up probability every second; increase it to reduce Gamma API calls.

## Environment

```powershell
$env:POLY_HTTPS_PROXY="http://127.0.0.1:7890"
$env:POLY_HTTP_TIMEOUT_SECONDS="8"
$env:POLY_HTTP_RETRIES="2"
$env:POLY_HTTP_RETRY_DELAY_SECONDS="0.25"
$env:POLY_GAMMA_API_URL="https://gamma-api.polymarket.com"
$env:POLY_DATA_API_URL="https://data-api.polymarket.com"
$env:POLY_CLOB_API_URL="https://clob.polymarket.com"
$env:POLY_CHAINLINK_STREAMS_API_URL="https://api.dataengine.chain.link"
$env:POLY_CHAINLINK_STREAMS_API_KEY="..."
$env:POLY_CHAINLINK_STREAMS_API_SECRET="..."
$env:POLY_CHAINLINK_BTC_FEED_ID="0x..."
$env:POLY_CHAINLINK_PRICE_DECIMALS="18"
```
