"""Startup report on the effective position sizes, with a margin sanity check.

The sizes come from config.INSTRUMENTS (built-in, or the `<pair>_units` add-on
option when set). The check warns when the sizes would breach the peak-margin cap
in ADR-0003 (82% of the balance); it never stops the add-on, because the
order-time check_margin() in oanda_client.py decides whether each trade opens.
"""
import config


def peak_margin(margins: dict, max_positions: int, reserve: float) -> float:
    """Worst case: the `max_positions` dearest positions held at once, plus the pairs bot."""
    biggest = sorted(margins.values(), reverse=True)[:max(max_positions, 0)]
    return sum(biggest) + reserve


def margin_warning(margins: dict, balance: float, max_positions: int,
                   cap: float, reserve: float):
    """A warning string when peak margin is above `cap` of `balance`, else None."""
    if balance <= 0:
        return None
    peak = peak_margin(margins, max_positions, reserve)
    pct = peak / balance
    # Whole percents, as the ADR and the message state them: ADR-0003's own sizes come
    # to $823 of $1,000 and are "82%", which must not warn against an 82% cap.
    if round(pct, 2) <= round(cap, 2):
        return None
    return (f'WARNING: peak margin ${peak:,.0f} is {pct:.0%} of the ${balance:,.0f} balance, '
            f'above the {cap:.0%} cap (ADR-0003). That is the {max_positions} dearest '
            f'position(s) plus ${reserve:,.0f} for the pairs bot. '
            'Lower a *_units option, or turn a pair off. Trading continues; the order-time '
            'margin check still refuses any order the account cannot afford.')


def sizes_lines() -> list:
    """One line per instrument: effective units, where the size came from, on/off."""
    lines = []
    for key, cfg in config.INSTRUMENTS.items():
        state = 'on' if config.ENABLED.get(key, True) else 'OFF'
        lines.append(f"{key}: {cfg['units_total']:,} units "
                     f"({config.UNITS_SOURCE.get(key, 'built-in')}), {state}")
    return lines


def startup_report(acct: dict, margin_required) -> list:
    """Log lines for the startup banner. `margin_required(oanda_instrument, units)` is
    oanda_client.margin_required, passed in so tests need no network."""
    lines = ['Position sizes: ' + '; '.join(sizes_lines())]
    try:
        margins = {k: margin_required(c['oanda'], c['units_total'])
                   for k, c in config.INSTRUMENTS.items()
                   if config.ENABLED.get(k, True)}
        balance = float(acct['balance'])
    except Exception as e:
        lines.append(f'Margin check skipped, could not price the positions: {type(e).__name__}')
        return lines
    warn = margin_warning(margins, balance, config.MAX_CONCURRENT_POSITIONS,
                          config.MARGIN_PEAK_CAP, config.PAIRS_BOT_MARGIN_RESERVE_USD)
    if warn:
        lines.append(warn)
    else:
        peak = peak_margin(margins, config.MAX_CONCURRENT_POSITIONS,
                           config.PAIRS_BOT_MARGIN_RESERVE_USD)
        lines.append(f'Margin check: peak ${peak:,.0f} of ${balance:,.0f} '
                     f'({peak / balance:.0%}), within the {config.MARGIN_PEAK_CAP:.0%} cap')
    return lines
