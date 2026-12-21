"""Long-only on Indian stocks (schemas.SIDES).

A retail investor in India cannot hold a cash-market short overnight, so the
workspace sends `sides: "auto"`: built-in strategies hold cash where they would
go short on .NS and .BO listings, and keep both sides elsewhere. The API's
default stays "both" so every published figure and old link means what it did.
"""

import pandas as pd
import pytest

from portfolio_validation import leg_positions, params_for_leg
from schemas import BacktestRequest, PortfolioRequest
from strategies import build_positions
from test_routes import AUTH, PRO, _prices, api  # noqa: F401 — `api` is a fixture

BASE = {"start": "2020-01-01", "end": "2024-01-01", "strategy": "macd"}
RULE = {
    "direction": "short",
    "entry": {"all": [{"left": {"ind": "close"}, "op": "<", "right": {"ind": "sma", "n": 50}}]},
    "exit": {"all": [{"left": {"ind": "close"}, "op": ">", "right": {"ind": "sma", "n": 50}}]},
}


def req(**kw):
    return BacktestRequest(**{**BASE, "ticker": "RELIANCE.NS", **kw})


class TestWhichSymbols:
    def test_default_keeps_both_sides(self):
        assert req().sides == "both"
        assert "long_only" not in req().strategy_params()

    @pytest.mark.parametrize("ticker,long_only", [("RELIANCE.NS", True), ("TCS.BO", True), ("AAPL", False)])
    def test_auto_is_long_only_on_indian_listings(self, ticker, long_only):
        assert req(ticker=ticker, sides="auto").long_only_for(ticker) is long_only
        assert ("long_only" in req(ticker=ticker, sides="auto").strategy_params()) is long_only

    def test_long_applies_everywhere(self):
        assert req(ticker="AAPL", sides="long").strategy_params()["long_only"] is True

    def test_unknown_value_is_refused(self):
        with pytest.raises(ValueError, match="sides must be one of"):
            req(sides="short")

    def test_an_own_rule_keeps_its_direction(self):
        r = req(strategy="rules", rule=RULE, sides="long")
        assert r.sides == "both"
        assert "long_only" not in r.strategy_params()

    def test_a_basket_lists_its_indian_legs(self):
        p = PortfolioRequest(**BASE, tickers=["AAPL", "INFY.NS", "TCS.NS"], sides="auto")
        assert p.strategy_params()["long_only"] == ["INFY.NS", "TCS.NS"]
        assert params_for_leg(p.strategy_params(), "AAPL")["long_only"] is False
        assert params_for_leg(p.strategy_params(), "TCS.NS")["long_only"] is True


class TestPositions:
    close = _prices(days=800)["Close"]

    def test_long_only_is_the_strategy_with_shorts_as_cash(self):
        both = build_positions(self.close, "macd", {})
        long = build_positions(self.close, "macd", {"long_only": True})
        assert (both < 0).any(), "the fixture must produce short days for this test to mean anything"
        assert (long >= 0).all()
        pd.testing.assert_series_equal(long, both.clip(lower=0))

    def test_an_unresolved_leg_list_is_refused(self):
        with pytest.raises(TypeError):
            build_positions(self.close, "macd", {"long_only": ["A"]})

    def test_basket_legs_follow_their_own_market(self):
        aligned = pd.DataFrame({"AAPL": self.close, "TCS.NS": self.close})
        pos = leg_positions(aligned, "macd", {"long_only": ["TCS.NS"]})
        assert (pos["AAPL"] < 0).any()
        assert (pos["TCS.NS"] >= 0).all()


class TestThroughTheApi:
    def test_backtest_has_no_short_days_under_auto_on_an_indian_stock(self, api):
        client, state = api
        state["profile"] = dict(PRO)
        both = client.post("/api/backtest", json={**BASE, "ticker": "RELIANCE.NS"}, headers=AUTH).json()
        auto = client.post("/api/backtest", json={**BASE, "ticker": "RELIANCE.NS", "sides": "auto"}, headers=AUTH).json()
        assert both["signals_summary"]["short_days"] > 0
        assert auto["signals_summary"]["short_days"] == 0
        assert auto["signals_summary"]["flat_days"] > both["signals_summary"]["flat_days"]
        saved = [d for p, d in state["db"].store.items() if p.startswith("runs/")]
        assert {d["params"]["sides"] for d in saved} == {"both", "auto"}

    def test_auto_leaves_a_us_stock_alone(self, api):
        client, state = api
        state["profile"] = dict(PRO)
        both = client.post("/api/backtest", json={**BASE, "ticker": "AAPL"}, headers=AUTH).json()
        auto = client.post("/api/backtest", json={**BASE, "ticker": "AAPL", "sides": "auto"}, headers=AUTH).json()
        assert auto["metrics"] == both["metrics"]

    def test_validation_tests_the_long_only_rule(self, api):
        client, state = api
        state["profile"] = dict(PRO)
        body = {**BASE, "ticker": "RELIANCE.NS", "permutation_trials": 100}
        both = client.post("/api/validate", json=body, headers=AUTH).json()
        auto = client.post("/api/validate", json={**body, "sides": "auto"}, headers=AUTH).json()
        assert auto["walk_forward"]["best_out_of_sample"] != both["walk_forward"]["best_out_of_sample"]

    def test_basket_mixes_markets(self, api):
        client, state = api
        state["profile"] = dict(PRO)
        body = {**BASE, "tickers": ["AAPL", "TCS.NS"], "sides": "auto"}
        r = client.post("/api/portfolio", json=body, headers=AUTH)
        assert r.status_code == 200, r.json()
