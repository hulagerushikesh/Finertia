import React from "react";
import table from "../lib/costModels.json";
import { Input } from "@/components/ui/input";

/**
 * The market cost models (backend/fees.py) as the workspace shows them.
 *
 * `costModels.json` is a copy of fees.describe(), kept equal by a backend
 * test, so the figure shown here is the figure the server will charge.
 */

const bps = (fraction) => (fraction * 10000).toFixed(2);

/** The DP charge (a flat fee per sale) as a fraction of the sale, Indian only. */
export function dpRate(model, tradeSizeInr) {
  return model === "india" && tradeSizeInr >= table.min_trade_size_inr ? table.dp_charge_inr / tradeSizeInr : 0;
}

/** Per-side cost and its parts for a market model at a given slippage and,
 * for India, the money in each stock (adds the DP charge on sales). */
export function marketCost(model, slippageBps, tradeSizeInr = null) {
  const m = table.models[model];
  if (!m) return null;
  const dp = dpRate(model, tradeSizeInr);
  const fixed = [
    ...m.charges.filter((c) => c.id !== "slippage"),
    ...(dp ? [{ id: "dp", label: "Depository charge (sales)", buy: 0, sell: dp }] : []),
  ];
  const slip = slippageBps / 10000;
  const buy = fixed.reduce((s, c) => s + c.buy, 0) + slip;
  const sell = fixed.reduce((s, c) => s + c.sell, 0) + slip;
  const parts = fixed
    .map((c) => ({ label: c.label, perSide: (c.buy + c.sell) / 2 }))
    .filter((p) => p.perSide > 0);
  return { label: m.label, buy, sell, perSide: (buy + sell) / 2, parts, asOf: table.as_of };
}

const inr = (n) => `₹${n.toLocaleString("en-IN")}`;

export default function CostModelField({ model, slippageBps, onSlippage, tradeSizeInr = null, onTradeSize, inputClass }) {
  const auto = model === "auto";
  const indian = auto || model === "india";
  const cost = marketCost(auto ? "india" : model, slippageBps, tradeSizeInr);
  const us = auto ? marketCost("us", slippageBps) : null;
  if (!cost) return null;
  return (
    <div className="flex flex-col gap-2" data-testid="market-cost">
      <label className="flex items-center justify-between gap-3 text-sm text-graphite" htmlFor="slippage-bps">
        Slippage (bps a side)
        <Input
          id="slippage-bps"
          type="number"
          className={`${inputClass || ""} w-24`}
          value={slippageBps}
          step={1}
          min={0}
          max={100}
          onChange={(e) => onSlippage(Number(e.target.value))}
        />
      </label>
      {indian && onTradeSize ? (
        <label className="flex items-center justify-between gap-3 text-sm text-graphite" htmlFor="trade-size-inr">
          Money in each stock (₹, optional)
          <Input
            id="trade-size-inr"
            type="number"
            className={`${inputClass || ""} w-28`}
            value={tradeSizeInr ?? ""}
            placeholder="e.g. 10000"
            step={1000}
            min={table.min_trade_size_inr}
            onChange={(e) => onTradeSize(e.target.value === "" ? null : Number(e.target.value))}
          />
        </label>
      ) : null}
      {auto ? (
        <p className="text-xs text-graphite leading-relaxed">
          Each ticker pays its own market&rsquo;s charges: NSE and BSE listings (.NS, .BO){" "}
          <span className="text-foreground font-mono">{bps(cost.perSide)} bps</span> a side, everything
          else <span className="text-foreground font-mono">{bps(us.perSide)} bps</span>, slippage included. In a
          portfolio, each holding is charged its own.
        </p>
      ) : (
      <p className="text-xs text-graphite leading-relaxed">
        <span className="text-foreground font-mono">{bps(cost.perSide)} bps</span> a side on average
        (buys {bps(cost.buy)}, sales {bps(cost.sell)}):{" "}
        {cost.parts.map((p) => `${p.label.toLowerCase()} ${bps(p.perSide)}`).join(", ")}, plus your slippage.
      </p>
      )}
      {indian && onTradeSize ? (
        <p className="text-xs text-graphite leading-relaxed" data-testid="dp-charge">
          {dpRate("india", tradeSizeInr)
            ? `Depository charge: ${inr(table.dp_charge_inr)} on every sale of ${inr(tradeSizeInr)}, ${bps(dpRate("india", tradeSizeInr))} bps of the sale${auto ? " on Indian listings" : ""}, included above.`
            : tradeSizeInr
            ? `Enter at least ${inr(table.min_trade_size_inr)} to include the depository charge.`
            : `Indian brokers charge about ${inr(table.dp_charge_inr)} on every sale, whatever its size. Enter the money in each stock to include it; on small amounts it is a large share of the cost.`}
        </p>
      ) : null}
      <p className="text-2xs text-faint leading-relaxed">
        {auto
          ? "Indian costs assume equity delivery with a zero-brokerage broker; US costs a commission-free broker. FINRA's per-share fee is left out."
          : model === "india"
          ? "Equity delivery with a zero-brokerage broker. An Indian account cannot hold a short position overnight."
          : "A commission-free broker. FINRA's per-share fee is under 0.1 bp on stocks above $20 and is left out."}{" "}
        Today&rsquo;s rates (as of {cost.asOf}), applied to the whole history.
      </p>
    </div>
  );
}
