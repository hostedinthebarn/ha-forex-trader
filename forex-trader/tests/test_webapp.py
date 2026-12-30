"""The dashboard API must not leak exception text to the client."""
import oanda_client
import webapp


def test_account_error_hides_detail(monkeypatch):
    secret = "boom-" + "internal-detail"

    def fail():
        raise RuntimeError(secret)

    monkeypatch.setattr(oanda_client, "get_account_summary", fail)
    resp = webapp.app.test_client().get("/api/account")
    assert resp.status_code == 500
    assert secret not in resp.get_data(as_text=True)
    assert resp.get_json() == {"error": "Account summary unavailable"}
