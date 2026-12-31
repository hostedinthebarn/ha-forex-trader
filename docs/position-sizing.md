# Position sizing in the Forex Trader add-on

Written for GEN-22 (v1.13.0).

## Where a size comes from

1. `INSTRUMENTS` in `forex-trader/trader/config.py` holds the built-in size for each pair. These are the ADR 0003 sizes: GBP/USD 8,000, GBP/JPY 8,000, EUR/USD 10,000, USD/CAD 10,000.
2. The add-on option `<pair>_units`, exported by `run.sh` as `<PAIR>_UNITS`, overrides the built-in size when it is set. `config.apply_units_overrides` does this once, at import.
3. Unset, blank, `null` or `0` keeps the built-in size. A value that is not a whole number, or is below 2, stops the add-on at startup.

Leg 1 (the TP1 partial) closes half, so `units_partial = units_total // 2`.

A trade already open keeps the size it was opened with. A change to an option applies to the next trade, after the add-on restarts.

## The on/off options

`<pair>_enabled: false` stops new entries on that pair. The pair stays in `INSTRUMENTS` so an open trade is still monitored to its close.

## Startup check

At startup the daemon logs each pair's effective size and where it came from, then compares peak margin with the balance:

- peak = the `max_concurrent_positions` dearest enabled positions + `PAIRS_BOT_MARGIN_RESERVE_USD` (default 288, ADR 0003's EUR/GBP position at 5,000 units)
- cap = `MARGIN_PEAK_CAP` (default 0.82, ADR 0003)

Above the cap it logs a `WARNING`; it doesn't send an e-mail. It never refuses to start. The order-time `check_margin` (`margin_safety_factor`) is still what decides whether a trade opens.

## Phase 2 (ADR 0004, proportional sizing)

ADR 0004's proportional sizing (`units = base_per_$1,000 x balance/1,000`, capped at 82% peak margin) is not built. When it is, it has to say how it interacts with these options. The simplest reading is that the option replaces the per-$1,000 base, so the scaling still applies to it. That is a decision for that task, not made here.
