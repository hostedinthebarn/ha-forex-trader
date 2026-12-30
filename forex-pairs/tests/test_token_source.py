"""The shared OANDA token file: precedence, fallback and rotation on a 401 (GEN-28)."""
import config
import oanda_client as oa
import pytest
import requests
import token_source as ts

# Built from pieces so no whole token-shaped literal sits in the repo.
OLD = "old-" + "tok" + "en"
NEW = "new-" + "tok" + "en"


@pytest.fixture
def token_file(tmp_path, monkeypatch):
    path = tmp_path / "oanda_token"
    monkeypatch.setenv(ts.TOKEN_FILE_ENV, str(path))
    monkeypatch.setenv(ts.OPTION_ENV, "option-" + "tok" + "en")
    return path


def test_file_wins_over_the_option_and_is_stripped(token_file):
    token_file.write_text(f"  {NEW}\n")
    assert ts.load_token() == (NEW, ts.SOURCE_FILE)


def test_missing_file_falls_back_to_the_option(token_file):
    assert ts.load_token() == ("option-" + "tok" + "en", ts.SOURCE_OPTION)


@pytest.mark.parametrize("content", ["", "   \n"])
def test_empty_file_counts_as_absent(token_file, content):
    token_file.write_text(content)
    assert ts.load_token()[1] == ts.SOURCE_OPTION


def test_no_token_anywhere_returns_empty(token_file, monkeypatch):
    monkeypatch.setenv(ts.OPTION_ENV, "")
    assert ts.load_token() == ("", "")


def test_path_comes_from_the_environment_with_a_default(monkeypatch):
    monkeypatch.delenv(ts.TOKEN_FILE_ENV, raising=False)
    assert ts.token_file_path() == ts.DEFAULT_TOKEN_FILE
    monkeypatch.setenv(ts.TOKEN_FILE_ENV, "/elsewhere/t")
    assert ts.token_file_path() == "/elsewhere/t"


class Resp:
    def __init__(self, status):
        self.status_code = status

    def json(self):
        return {"ok": 1}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(str(self.status_code))


@pytest.fixture
def wire(monkeypatch, token_file):
    """Scripted responses; records the bearer token and each sleep."""
    seen, sleeps, script = [], [], []
    monkeypatch.setattr(oa.time, "sleep", sleeps.append)
    monkeypatch.setitem(oa._HEADERS, "Authorization", f"Bearer {OLD}")
    monkeypatch.setattr(config, "OANDA_TOKEN", OLD)

    def fake_get(url, **kw):
        seen.append(kw["headers"]["Authorization"])
        return script.pop(0)
    monkeypatch.setattr(requests, "get", fake_get)
    return seen, sleeps, script, token_file


def test_rotated_file_is_picked_up_on_a_401_without_waiting(wire):
    seen, sleeps, script, token_file = wire
    token_file.write_text(NEW)
    script += [Resp(401), Resp(200)]
    assert oa._get("/x") == {"ok": 1}
    assert seen == [f"Bearer {OLD}", f"Bearer {NEW}"]
    assert sleeps == []
    assert config.OANDA_TOKEN == NEW


def test_unchanged_file_keeps_the_short_401_schedule_then_raises(wire):
    seen, sleeps, script, token_file = wire
    token_file.write_text(OLD)
    script += [Resp(401)] * 3
    with pytest.raises(requests.exceptions.HTTPError):
        oa._get("/x")
    assert script == [] and sleeps == [1, 3]
    assert set(seen) == {f"Bearer {OLD}"}


def test_absent_file_on_a_401_is_the_old_behaviour(wire):
    seen, sleeps, script, _ = wire
    script += [Resp(401)] * 3
    with pytest.raises(requests.exceptions.HTTPError):
        oa._get("/x")
    assert sleeps == [1, 3]


def test_a_rotated_token_that_is_also_rejected_does_not_loop(wire):
    seen, sleeps, script, token_file = wire
    token_file.write_text(NEW)
    script += [Resp(401)] * 4
    with pytest.raises(requests.exceptions.HTTPError):
        oa._get("/x")
    assert seen[:2] == [f"Bearer {OLD}", f"Bearer {NEW}"]
    assert sleeps == [1, 3]
