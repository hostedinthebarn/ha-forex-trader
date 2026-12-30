# OANDA token: one shared file (GEN-28, ADR-0006)

Forex Trader and Forex Pairs use the same OANDA token. It lives in one file on
the shared `/share` volume, so a rotation is applied once.

## How the add-ons find it

1. The file named by the `oanda_token_file` option (default `/share/forex/oanda_token`).
   Whitespace is stripped; an empty file counts as missing.
2. If the file is missing or empty, the add-on's own `oanda_token` option.

The startup log line `[config] OANDA token source: file` (or `option`) shows
which was used. The token itself is never logged.

On a `401` the file is read again. If it now holds a different token, the
request is retried straight away with it, with no restart. If it is unchanged,
the short 401 retries from ADR-0005 apply and then the call fails as before
(a revoked token still raises and trips the health watchdog).

## Rotating the token

1. Write the new token to `/share/forex/oanda_token` (one line, mode 600).
2. Update `projects/forex/.env` on the dev machine. It is a separate local copy
   and is not generated from the file.
3. Check both add-on logs for a successful candle fetch. Nothing needs restarting.

The `oanda_token` option can stay as a fallback; if it is left stale, it only
matters when the file is missing.

## Decision record

- Option A of GEN-28: shared file with the option as fallback, over a Supervisor
  secret or one add-on serving the other. Both add-ons already map `share:rw`.
- Path comes from the `oanda_token_file` option, not code.
- Accepted risk: a bad token in the file stops both bots at once. The 401 alert
  work (GEN-27) is the safety net.
