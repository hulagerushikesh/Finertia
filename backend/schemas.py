"""Request models and their validation rules.

Deliberately free of any Firebase or FastAPI-app dependency, so the validation
logic can be imported and tested without credentials.
"""

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from fees import DEFAULT_SLIPPAGE_BPS, MIN_TRADE_SIZE_INR, MODELS as _MARKETS, market_for, per_side as market_per_side
from rules import validate as validate_rule
from strategies import RULE_STRATEGY, STRATEGY_NAMES, longest_window

# Which fields each strategy actually consumes. Everything else on the model
# keeps its default and is ignored for that strategy.
STRATEGY_FIELDS = {
    "momentum": ("momentum_lookback", "ma_window", "momentum_threshold"),
    "macd": ("macd_fast", "macd_slow", "macd_signal"),
    "bollinger": ("bb_window", "bb_std"),
    RULE_STRATEGY: ("rule",),
}

TRADING_DAYS_PER_YEAR = 252
CALENDAR_DAYS_PER_YEAR = 365
# NSE symbols run long: BHARTIARTL.NS and BAJAJ-AUTO.NS are 13.
MAX_TICKER_LEN = 20
# ScanRequest.universe for one of the user's own lists (api/routes/watchlists.py).
WATCHLIST = "watchlist"
TICKER_PUNCTUATION = ".-^=&"

# Fields that belong to the risk overlays rather than to a strategy. A run
# document stores strategy params and overlay params in one flat map, so this
# is what /api/compare splits them back apart with — single source of truth, so
# adding an overlay field cannot leave the two halves disagreeing.
RISK_KEYS = ("stop_loss", "take_profit", "sizing", "target_vol", "vol_window", "max_leverage")
# How the cost was chosen (fees.py); stored beside transaction_cost, which is
# the per-side figure it resolved to.
COST_KEYS = ("cost_model", "slippage_bps", "trade_size_inr")
COST_MODELS = ("flat", "auto", *_MARKETS)
# Which sides a built-in strategy may take. "both" is long and short, as the
# strategies were written; "long" holds cash where they would go short; "auto"
# is long-only on NSE and BSE listings and both elsewhere, because a retail
# investor in India cannot hold a cash-market short overnight (only through
# F&O, which Finertia does not model). An own rule names its direction itself,
# so this does not apply to it.
SIDES = ("both", "long", "auto")


class BacktestRequest(BaseModel):
    """Parameters for a backtest run.

    Every strategy's parameters live on one flat model. Only those belonging to
    the selected strategy are read.
    """

    ticker: str
    start: str
    end: str
    strategy: str = "momentum"
    transaction_cost: float = Field(0.001, ge=0.0, le=0.1)

    # Momentum
    momentum_lookback: int = Field(20, ge=5, le=200)
    ma_window: int = Field(50, ge=5, le=300)
    momentum_threshold: float = Field(0.02, ge=0.0, le=1.0)

    # MACD
    macd_fast: int = Field(12, ge=2, le=100)
    macd_slow: int = Field(26, ge=3, le=200)
    macd_signal: int = Field(9, ge=2, le=100)

    # Bollinger
    bb_window: int = Field(20, ge=5, le=200)
    bb_std: float = Field(2.0, ge=0.5, le=4.0)

    # Your own rule (strategy "rules"): JSON as described in rules.py, checked
    # and put in canonical form (defaults filled in) by the model validator.
    rule: Optional[dict] = None

    # Risk overlays — independent of the strategy, so every one of them gets
    # stops and sizing without knowing they exist.
    stop_loss: Optional[float] = Field(None, gt=0, le=0.9)
    take_profit: Optional[float] = Field(None, gt=0, le=5.0)
    sizing: str = "fixed"
    target_vol: float = Field(0.15, gt=0, le=2.0)
    vol_window: int = Field(20, ge=2, le=250)
    max_leverage: float = Field(2.0, gt=0, le=5.0)

    # Costs. "flat" charges `transaction_cost` per side as given (the old,
    # and default, behaviour). "us" or "india" replace it with that market's
    # real charges plus `slippage_bps` (fees.py), resolved once below so every
    # downstream path — backtest, validation, scan, compare — sees one number.
    cost_model: str = "flat"
    slippage_bps: float = Field(DEFAULT_SLIPPAGE_BPS, ge=0, le=100)
    # Money in each stock, in rupees. Optional: given, Indian listings also pay
    # the flat depository charge on every sale as a share of this amount.
    # Range checked after flat and US runs drop it, so a leftover small value
    # from an earlier India set-up cannot block a US run.
    trade_size_inr: Optional[float] = Field(None, le=1e9)

    # Sides (SIDES above). "both" by default, so every published figure and
    # every existing link keeps its meaning; the workspace sends "auto".
    sides: str = "both"

    def cost_params(self) -> dict:
        """How the cost was set, saved beside the per-side figure it became."""
        out = {"cost_model": self.cost_model, "slippage_bps": self.slippage_bps}
        if self.trade_size_inr is not None:
            out["trade_size_inr"] = self.trade_size_inr
        return out

    def long_only_for(self, symbol: str) -> bool:
        """Whether this symbol's built-in strategy positions are held long-only."""
        if self.strategy == RULE_STRATEGY:
            return False
        if self.sides == "auto":
            return market_for(symbol) == "india"
        return self.sides == "long"

    def cost_for(self, symbol: str) -> float:
        """Per-side cost for one symbol. Only "auto" differs by symbol: an NSE
        or BSE listing pays India's charges, anything else the US ones."""
        if self.cost_model == "auto":
            return market_per_side(market_for(symbol), self.slippage_bps, self.trade_size_inr)
        return self.transaction_cost

    def risk_params(self) -> dict:
        """The overlay settings, separated from the signal parameters."""
        return {k: getattr(self, k) for k in RISK_KEYS}

    def warmup_bars(self) -> int:
        """Bars needed before the config can produce a real, sized position.

        Volatility targeting needs its own trailing window on top of whatever
        the indicator needs — without counting it, a range long enough for the
        signal but not the sizing returns an all-flat backtest with no
        explanation.
        """
        warmup = longest_window(self.strategy, self.strategy_params())
        if self.sizing == "vol_target":
            warmup = max(warmup, self.vol_window)
        return warmup

    @field_validator("sizing")
    @classmethod
    def _validate_sizing(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned not in ("fixed", "vol_target"):
            raise ValueError("sizing must be 'fixed' or 'vol_target'")
        return cleaned

    def strategy_params(self) -> dict:
        """Only the parameters the selected strategy actually consumes, plus
        `long_only: True` when its short positions are to be held as cash
        (strategies.build_positions reads it)."""
        params = {k: getattr(self, k) for k in STRATEGY_FIELDS.get(self.strategy, ())}
        if self.long_only_for(self.ticker):
            params["long_only"] = True
        return params

    @field_validator("strategy")
    @classmethod
    def _validate_strategy(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned not in STRATEGY_NAMES and cleaned != RULE_STRATEGY:
            raise ValueError(
                f"Unknown strategy '{v}'. Choose one of: {', '.join(STRATEGY_NAMES)}, "
                f"or {RULE_STRATEGY} with a rule."
            )
        return cleaned

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if not cleaned:
            raise ValueError("Ticker is required")
        if len(cleaned) > MAX_TICKER_LEN:
            raise ValueError(f"Ticker must be {MAX_TICKER_LEN} characters or fewer")
        # & is for NSE names such as M&M.NS (Mahindra & Mahindra).
        if not all(c.isalnum() or c in TICKER_PUNCTUATION for c in cleaned):
            raise ValueError("Ticker may only contain letters, digits, and . - ^ = &")
        return cleaned

    @field_validator("start", "end")
    @classmethod
    def _validate_date_format(cls, v: str) -> str:
        try:
            datetime.strptime(v.strip(), "%Y-%m-%d")
        except ValueError:
            raise ValueError(f"'{v}' is not a valid date — use YYYY-MM-DD") from None
        return v.strip()

    @model_validator(mode="after")
    def _validate_range(self) -> "BacktestRequest":
        start_d = datetime.strptime(self.start, "%Y-%m-%d").date()
        end_d = datetime.strptime(self.end, "%Y-%m-%d").date()

        if start_d >= end_d:
            raise ValueError("Start date must be before end date")
        if end_d > date.today():
            raise ValueError("End date cannot be in the future")

        if self.cost_model not in COST_MODELS:
            raise ValueError(f"cost_model must be one of: {', '.join(COST_MODELS)}")
        if self.cost_model == "flat":
            # Slippage only means something inside a market model; pinned so
            # it cannot split the result cache's key for the same flat run.
            self.slippage_bps = DEFAULT_SLIPPAGE_BPS
        if self.cost_model in ("flat", "us"):
            # The DP charge is Indian; dropped for the same reason.
            self.trade_size_inr = None
        if self.trade_size_inr is not None and self.trade_size_inr < MIN_TRADE_SIZE_INR:
            raise ValueError(
                f"Money in each stock must be at least ₹{MIN_TRADE_SIZE_INR:,.0f}; below that the "
                "depository charge alone is over 1.5% of every sale."
            )
        if self.cost_model == "auto":
            self.transaction_cost = self.cost_for(self.ticker)
        elif self.cost_model != "flat":
            self.transaction_cost = market_per_side(self.cost_model, self.slippage_bps, self.trade_size_inr)

        if self.sides not in SIDES:
            raise ValueError(f"sides must be one of: {', '.join(SIDES)}")
        if self.strategy == RULE_STRATEGY:
            # A rule names its own direction; pinned so the setting cannot
            # split the result cache's key for the same rule.
            self.sides = "both"

        if self.strategy == "macd" and self.macd_fast >= self.macd_slow:
            raise ValueError("MACD fast period must be shorter than the slow period")

        if self.strategy == RULE_STRATEGY:
            if self.rule is None:
                raise ValueError("Strategy 'rules' needs a rule: an entry and an exit.")
            # RuleError is a ValueError, so a bad rule is a 422 naming the fault.
            self.rule = validate_rule(self.rule)
        else:
            # A rule sent with a built-in strategy is ignored, and dropped so it
            # cannot split the result cache's key for the same run.
            self.rule = None

        # Indicators need a full window of history before they emit a real
        # signal, so a range shorter than the warm-up gives an all-flat backtest.
        if (
            self.stop_loss is not None
            and self.take_profit is not None
            and self.take_profit <= self.stop_loss
        ):
            raise ValueError(
                "Take-profit must be further from entry than the stop-loss, "
                "otherwise every trade closes at a profit target it reaches first by chance."
            )

        calendar_days = (end_d - start_d).days
        approx_trading_days = int(calendar_days * TRADING_DAYS_PER_YEAR / CALENDAR_DAYS_PER_YEAR)
        signal_warmup = longest_window(self.strategy, self.strategy_params())
        warmup = self.warmup_bars()
        if warmup >= approx_trading_days:
            # Name whichever component is actually binding — "this config needs
            # 200 bars" leaves the user guessing which knob to turn.
            driver = (
                f"the {self.strategy} strategy needs {signal_warmup} bars"
                if signal_warmup >= warmup
                else f"volatility targeting needs {self.vol_window} bars"
            )
            raise ValueError(
                f"Date range {self.start} → {self.end} is too short: "
                f"~{approx_trading_days} trading days available, "
                f"but {driver} to warm up. Widen the date range, reduce the "
                "indicator windows, or shorten the volatility window."
            )
        return self


class ValidateRequest(BacktestRequest):
    """A backtest config plus the knobs for the overfitting checks."""

    split_ratio: float = Field(0.7, ge=0.5, le=0.9)
    permutation_trials: int = Field(500, ge=100, le=2000)
    # Folds for the rolling walk-forward. 2 is the coarsest reading that is
    # still a distribution; past 8 the segments on a typical 5y request drop
    # under the purge floor.
    rolling_folds: int = Field(4, ge=2, le=8)


class ScanRequest(BacktestRequest):
    """One strategy across every stock in a tracked index (scan.py), or in
    one of the user's watchlists (`universe` "watchlist" and its id).

    Every strategy and risk field is the backtest's own, validated the same
    way. The inherited `ticker` is a placeholder for the parent's checks; the
    scan supplies each stock in turn.
    """

    universe: str
    watchlist_id: Optional[str] = Field(None, min_length=1, max_length=64)

    @model_validator(mode="before")
    @classmethod
    def _seed_ticker(cls, data):
        if isinstance(data, dict) and not data.get("ticker"):
            data = {**data, "ticker": "SCAN"}
        return data

    @field_validator("universe")
    @classmethod
    def _known_universe(cls, v: str) -> str:
        from api.routes.scans import SCANNABLE  # noqa: PLC0415 — avoids an import cycle

        if v not in SCANNABLE and v != WATCHLIST:
            raise ValueError(f"Scans cover {', '.join(SCANNABLE)} or one of your watchlists for now.")
        return v

    @model_validator(mode="after")
    def _watchlist_named(self):
        if self.universe == WATCHLIST and not self.watchlist_id:
            raise ValueError("Say which watchlist to scan.")
        return self


class PortfolioRequest(BacktestRequest):
    """One strategy run across several tickers and combined into a portfolio.

    Inherits every strategy and risk rule from BacktestRequest so a portfolio
    leg is validated exactly like a single-ticker run. The inherited `ticker`
    field is populated from the first entry of `tickers` before validation, so
    the parent's date/warm-up checks have something to work with.
    """

    tickers: list[str] = Field(..., min_length=2, max_length=10)
    weighting: str = "equal"
    weight_window: int = Field(60, ge=2, le=250)
    max_weight: float = Field(1.0, gt=0, le=1.0)

    @model_validator(mode="before")
    @classmethod
    def _seed_ticker(cls, data):
        if isinstance(data, dict) and data.get("tickers"):
            first = next((t for t in data["tickers"] if str(t).strip()), None)
            if first:
                data = {**data, "ticker": first}
        return data

    @model_validator(mode="after")
    def _auto_cost_across_legs(self) -> "PortfolioRequest":
        # Under "auto" each leg pays its own market's cost (cost_for). The
        # single transaction_cost kept on the request — and saved with the
        # run — is then their plain average, for display.
        if self.cost_model == "auto":
            costs = [self.cost_for(t) for t in self.tickers]
            self.transaction_cost = sum(costs) / len(costs)
        return self

    def strategy_params(self) -> dict:
        """As for one stock, except `long_only` lists the legs it applies to:
        under "auto" a basket can mix Indian and US names."""
        params = {k: getattr(self, k) for k in STRATEGY_FIELDS.get(self.strategy, ())}
        legs = [t for t in self.tickers if self.long_only_for(t)]
        if legs:
            params["long_only"] = legs
        return params

    def leg_costs(self) -> "dict[str, float] | float":
        """Per-leg costs under "auto", else the one shared figure."""
        if self.cost_model == "auto":
            return {t: self.cost_for(t) for t in self.tickers}
        return self.transaction_cost

    @field_validator("tickers")
    @classmethod
    def _clean_tickers(cls, v: list[str]) -> list[str]:
        cleaned = [t.strip().upper() for t in v if t and t.strip()]
        if len(cleaned) < 2:
            raise ValueError("A portfolio needs at least two tickers")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError(
                "The same ticker appears more than once — that is a bigger "
                "position in one name, not a second holding."
            )
        for symbol in cleaned:
            if len(symbol) > MAX_TICKER_LEN or not all(c.isalnum() or c in TICKER_PUNCTUATION for c in symbol):
                raise ValueError(f"'{symbol}' is not a valid ticker")
        return cleaned

    @field_validator("weighting")
    @classmethod
    def _validate_weighting(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if cleaned not in ("equal", "inverse_vol"):
            raise ValueError("weighting must be 'equal' or 'inverse_vol'")
        return cleaned

    @model_validator(mode="after")
    def _validate_portfolio(self) -> "PortfolioRequest":
        n = len(self.tickers)
        if self.max_weight * n < 1.0:
            raise ValueError(
                f"A cap of {self.max_weight} cannot fill a book of {n} tickers — "
                f"it must be at least {1 / n:.3f}."
            )
        return self

    def warmup_bars(self) -> int:
        """Portfolio warm-up also has to cover the weighting window."""
        warmup = super().warmup_bars()
        if self.weighting == "inverse_vol":
            warmup = max(warmup, self.weight_window)
        return warmup


class PortfolioValidateRequest(PortfolioRequest):
    """A portfolio config plus the knobs for the overfitting checks."""

    split_ratio: float = Field(0.7, ge=0.5, le=0.9)
    permutation_trials: int = Field(500, ge=100, le=2000)


class CompareRequest(BaseModel):
    """Run ids to overlay against each other.

    Capped at four because the comparison chart stops being readable beyond that,
    and each id costs one market-data fetch plus a full recompute.
    """

    run_ids: list[str] = Field(..., min_length=2, max_length=4)

    @field_validator("run_ids")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v if s and s.strip()]
        if len(cleaned) < 2:
            raise ValueError("Select at least two runs to compare")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("The same run was selected more than once")
        return cleaned


class UserPatch(BaseModel):
    """Allowed fields for admin user patch."""

    isActive: Optional[bool] = None
    role: Optional[str] = None
    # Granted by hand, for testers and comps while Stripe is not live. The
    # route checks it against plans.PLAN_NAMES.
    plan: Optional[str] = None


class DeleteAccountRequest(BaseModel):
    """The account's email address, typed by the user, as the confirmation.

    An API-level guard, not only a UI one: a stray DELETE (a script, a
    replayed request) cannot erase an account without naming it.
    """

    confirm: str = Field(..., max_length=320)
