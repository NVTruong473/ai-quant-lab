# Gate 01C — Data Integrity & Full Coverage

Status: OPEN; no live acceptance yet.

## Scope
Vietnam HOSE research only, free Colab, no real trading, one standalone final notebook. No paid fallback. GitHub stores code, not raw datasets or API keys.

## Observed Gate 01B-R1 evidence (user's Colab report, 2026-11-28)
Both F-Fin URLs returned HTTP 200 and completed downloads: 50,384,057 and 157,137,186 decoded bytes. 100,000 rows per source were sampled; 199,610 passed structural checks, 390 rejected. 159 distinct candidate symbols across both sources. Both scans were truncated; coverage is unknown. Same publisher is not an independent cross-check. Root keys: Candles `tickers`, `crypto_gold`, `indices`; VN500 `companies`, `macro`, `generated_at`, `dividend_source`, `precious_metals`. Candles ticker entries have H4/D1/W1. Timestamp semantics and price/volume units remain unresolved. License/underlying third-party rights require review before production or training.

## Acceptance tasks
1. Inspect actual structure separately for each source, excluding non-equity paths. Preserve VND as a ticker when explicitly keyed under tickers.
2. Count all source entries and all parsed/rejected records; never infer full coverage from a capped sample. Retain reason and source path.
3. Preserve original timestamps; resolve timezone and timeframe explicitly before canonical conversion. Never infer timezone silently.
4. Verify authoritative HOSE security universe with as-of date and instrument type; report missing and extra symbols separately.
5. Cross-check price, volume, corporate actions and timestamps against an independent permitted source; distinguish adjusted and raw series.
6. Verify license, zero cost, bounded downloads, network allowlist, reproducibility and recovery. Realtime remains unverified.
7. Run local regression tests, then Colab live canary and full scan; publish evidence without raw data or credentials. No PASS from documentation alone.

## Current gate
GATE01B_R1_HISTORICAL_CANDIDATE_FOUND_UNVERIFIED. Gate 02 and ML remain blocked pending source acceptance.
