"""The backtest body's JSON is byte-for-byte what it was before the fast
render: the result cache stores these bytes and the page reads them."""

import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.encoders import jsonable_encoder

from api.routes.backtests import _compute, _render
from schemas import BacktestRequest
from strategies import STRATEGY_NAMES


def _old_render(content) -> bytes:
    return json.dumps(
        jsonable_encoder(content), ensure_ascii=False, allow_nan=False, indent=None, separators=(",", ":")
    ).encode("utf-8")


def _prices():
    idx = pd.bdate_range("2016-01-01", "2026-01-01")
    rng = np.random.default_rng(3)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(idx))))
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": 1e6}, index=idx)


@pytest.mark.parametrize("strategy", STRATEGY_NAMES)
def test_a_backtest_body_renders_to_the_same_bytes(strategy):
    req = BacktestRequest(ticker="AAPL", strategy=strategy, start="2016-01-01", end="2026-01-01")
    _, body = _compute(req, _prices())
    assert _render(body) == _old_render(body)


def test_odd_values_render_as_before():
    content = {
        "np_float": np.float64(0.1), "date": dt.date(2026, 1, 2), "when": dt.datetime(2026, 1, 2, 3, 4),
        "tuple": (1, 2), "nested": [{"a": (np.float64(3.5),)}], "text": "₹ é", 4: "int key",
        "none": None, "bool": True,
    }
    assert _render(content) == _old_render(content)


@pytest.mark.parametrize("content", [
    {"np_int": np.int64(7)},           # a value neither path can encode
    {np.int64(5): "numpy key"},        # a key json.dumps refuses: the fallback walk
])
def test_what_failed_before_fails_the_same_way(content):
    with pytest.raises(ValueError):
        _old_render(content)
    with pytest.raises(ValueError):
        _render(content)


def test_nan_is_still_refused():
    with pytest.raises(ValueError):
        _render({"x": float("nan")})
