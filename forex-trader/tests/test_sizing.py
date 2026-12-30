"""Position-size options (`<pair>_units`) and the startup margin check (GEN-22)."""
import copy

import pytest

import config
import sizing
from conftest import config_in_subprocess


def fresh():
    return copy.deepcopy(config.INSTRUMENTS)


# ── parse_units_override ──────────────────────────────────────────────────────

@pytest.mark.parametrize("raw", [None, "", "  ", "null", "None", "0"])
def test_unset_blank_null_or_zero_keeps_the_built_in_size(raw):
    env = {} if raw is None else {"GBPUSD_UNITS": raw}
    assert config.parse_units_override("GBPUSD", env) is None


def test_a_number_overrides():
    assert config.parse_units_override("GBPUSD", {"GBPUSD_UNITS": " 6000 "}) == 6000


@pytest.mark.parametrize("raw", ["abc", "8k", "7.5", "-8000", "1"])
def test_unusable_values_stop_startup_with_a_clear_message(raw):
    with pytest.raises(ValueError, match="GBPUSD_UNITS"):
        config.parse_units_override("GBPUSD", {"GBPUSD_UNITS": raw})


# ── apply_units_overrides ─────────────────────────────────────────────────────

def test_override_sets_total_and_half_and_reports_the_source():
    instruments = fresh()
    sources = config.apply_units_overrides(
        instruments, {"GBPUSD_UNITS": "6001", "USDCAD_UNITS": "0"})
    assert instruments["GBPUSD"]["units_total"] == 6001
    assert instruments["GBPUSD"]["units_partial"] == 3000
    assert sources["GBPUSD"] == "option"
    # 0 keeps the built-in size
    assert instruments["USDCAD"]["units_total"] == config.INSTRUMENTS["USDCAD"]["units_total"]
    assert sources["USDCAD"] == "built-in"


def test_no_options_changes_nothing():
    instruments = fresh()
    sources = config.apply_units_overrides(instruments, {})
    assert instruments == config.INSTRUMENTS
    assert set(sources.values()) == {"built-in"}


def test_built_in_sizes_still_match_adr_0003():
    sizes = {k: c["units_total"] for k, c in config.INSTRUMENTS.items()}
    assert sizes == {"GBPUSD": 8000, "EURUSD": 10000, "GBPJPY": 8000, "USDCAD": 10000}


def test_config_applies_the_env_options_at_import(tmp_path):
    env = {"GBPUSD_UNITS": "5000"}
    assert config_in_subprocess(tmp_path, "INSTRUMENTS['GBPUSD']['units_total']", env) == "5000"
    assert config_in_subprocess(tmp_path, "INSTRUMENTS['GBPUSD']['units_partial']", env) == "2500"
    assert config_in_subprocess(tmp_path, "UNITS_SOURCE['GBPUSD']", env) == "option"
    assert config_in_subprocess(tmp_path, "UNITS_SOURCE['EURUSD']", env) == "built-in"


def test_config_import_fails_loudly_on_a_bad_option(tmp_path):
    import subprocess
    with pytest.raises(subprocess.CalledProcessError) as e:
        config_in_subprocess(tmp_path, "UNITS_SOURCE", {"GBPJPY_UNITS": "lots"})
    assert "GBPJPY_UNITS='lots'" in e.value.stderr


def test_a_disabled_pair_stays_known_so_an_open_trade_is_still_monitored(tmp_path):
    env = {"USDCAD_ENABLED": "false"}
    assert config_in_subprocess(tmp_path, "ENABLED['USDCAD']", env) == "False"
    assert config_in_subprocess(tmp_path, "INSTRUMENTS.__contains__('USDCAD')", env) == "True"


# ── margin warning ────────────────────────────────────────────────────────────

ADR_0003 = {"GBPUSD": 535.0, "EURUSD": 230.0, "GBPJPY": 535.0, "USDCAD": 200.0}


def test_adr_0003_sizes_sit_exactly_at_the_cap_and_do_not_warn():
    # GBP_USD @8k ($535) + pairs @5k ($288) = $823 on $1,000
    assert sizing.margin_warning(ADR_0003, 1000, 1, 0.82, 288) is None


def test_ten_thousand_gbp_units_warn():
    margins = dict(ADR_0003, GBPUSD=669.0, GBPJPY=669.0)
    msg = sizing.margin_warning(margins, 1000, 1, 0.82, 288)
    assert msg.startswith("WARNING")
    assert "96%" in msg and "82%" in msg


def test_two_slots_add_the_two_dearest_positions():
    assert sizing.peak_margin(ADR_0003, 2, 288) == pytest.approx(535 + 535 + 288)
    assert sizing.margin_warning(ADR_0003, 1000, 2, 0.82, 288) is not None


def test_a_larger_balance_lifts_the_warning():
    margins = dict(ADR_0003, GBPUSD=669.0)
    assert sizing.margin_warning(margins, 2000, 1, 0.82, 288) is None


def test_zero_balance_does_not_divide_by_zero():
    assert sizing.margin_warning(ADR_0003, 0, 1, 0.82, 288) is None


# ── startup report ────────────────────────────────────────────────────────────

def fake_margin(rate_by_instrument):
    return lambda instrument, units: units * rate_by_instrument[instrument]


RATES = {"GBP_USD": 1.34 * 0.05, "GBP_JPY": 1.34 * 0.05, "EUR_USD": 1.16 * 0.02, "USD_CAD": 0.02}


def test_report_lists_sizes_sources_and_the_margin_line():
    lines = sizing.startup_report({"balance": "1000.00"}, fake_margin(RATES))
    assert lines[0].startswith("Position sizes: GBPUSD: 8,000 units (built-in), on;")
    assert "USDCAD: 10,000 units (built-in), on" in lines[0]
    assert lines[1].startswith("Margin check: peak $")
    assert "within the 82% cap" in lines[1]


def test_report_warns_when_sizes_breach_the_cap(monkeypatch):
    monkeypatch.setitem(config.INSTRUMENTS["GBPUSD"], "units_total", 10_000)
    monkeypatch.setitem(config.UNITS_SOURCE, "GBPUSD", "option")
    lines = sizing.startup_report({"balance": "1000.00"}, fake_margin(RATES))
    print("\n".join(lines))   # shown with -s: the startup log for the breach case
    assert "GBPUSD: 10,000 units (option), on" in lines[0]
    assert lines[1].startswith("WARNING: peak margin $958")


def test_a_disabled_pair_is_left_out_of_the_peak(monkeypatch):
    monkeypatch.setitem(config.INSTRUMENTS["GBPUSD"], "units_total", 10_000)
    monkeypatch.setitem(config.ENABLED, "GBPUSD", False)
    lines = sizing.startup_report({"balance": "1000.00"}, fake_margin(RATES))
    assert "GBPUSD: 10,000 units (built-in), OFF" in lines[0]
    assert lines[1].startswith("Margin check:")


def test_report_survives_a_pricing_failure():
    def boom(instrument, units):
        raise RuntimeError("no price")
    lines = sizing.startup_report({"balance": "1000.00"}, boom)
    assert len(lines) == 2 and "Margin check skipped" in lines[1]
