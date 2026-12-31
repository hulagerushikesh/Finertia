/**
 * /learn/judge-a-trading-rule: a guided course in seven steps.
 *
 * One stock, one simple rule, then the reader's own rule, each step opened in
 * Finertia with one click and followed by the numbers the reader should see.
 * It came out of the author working through these same lessons
 * (planning/USER-LESSONS.md). Every expected number is in courseFigures.json,
 * written by backend/scripts/build_course_figures.py from the engine's own
 * backtest, validation and scan code, so the page cannot quote a result the
 * engine does not give. course.test.jsx ties the sentences to that file.
 *
 * It teaches how to judge a rule. It never says a rule is worth trading, and
 * learnCompliance.test.jsx reads it like every other article.
 */
import React from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { DocSection as Section } from "../../components/Prose";
import { checklist } from "../../components/TrustChecklist";
import FIG from "../../lib/courseFigures.json";

const LINK = "text-pencil underline underline-offset-2";
const R = FIG.rules;
const PERIOD = `${FIG.start.slice(0, 4)}–${FIG.end.slice(0, 4)}`;

/** The workspace or Scan, opened on the course's set-up with this rule. */
export function courseLink(page, key) {
  const q = new URLSearchParams({
    ticker: FIG.ticker,
    start: FIG.start,
    end: FIG.end,
    strategy: "rules",
    cost_model: FIG.cost_model,
    slippage_bps: String(FIG.slippage_bps),
    rule: JSON.stringify(R[key].rule),
    sizing: "fixed",
  });
  return `/${page}?${q.toString()}`;
}

const lakh = (totalReturn) => `₹${(1 + totalReturn).toFixed(2)} lakh`;
const pct = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1)}%`;
const bps = (x) => `${Math.round(x * 10000)} bps`;
const luck = (n) => Number(n.toFixed(1));
const checks = (v) => `${v.passed} of ${v.counted}`;

function Open({ to, children }) {
  return (
    <p>
      <Button asChild size="sm">
        <Link to={to}>{children}</Link>
      </Button>
    </p>
  );
}

function Expect({ children }) {
  return (
    <div className="sheet px-4 py-3 text-sm text-foreground" data-testid="expect">
      <p className="eyebrow mb-1.5">What you should see</p>
      {children}
    </div>
  );
}

function Question({ children }) {
  return (
    <p className="border-l-2 border-pencil pl-3 text-foreground">
      <span className="font-medium">Your turn:</span> {children}
    </p>
  );
}

const TH = "text-left font-mono text-2xs uppercase tracking-wider text-faint font-medium py-2 pr-4 align-bottom";
const TD = "py-2 pr-4 align-top";

export default function Course() {
  const base = R.sma200;
  const v = base.validation;
  const ex = ["sma200", "rsi_dip", "breakout"];
  return (
    <>
      <Section id="start" title="Before you start">
        <p>
          Every step uses the same set-up: Reliance ({FIG.ticker}), {PERIOD}, Indian costs as the
          market charges them, and a fixed position size. The buttons open Finertia already set
          up, so the only thing you change is what a step asks you to.
        </p>
        <p>
          You need a free account. The backtests and scans count as ordinary runs; Validation
          has a smaller monthly allowance (see <Link to="/limits" className={LINK}>Limits</Link>),
          and the whole course uses at most three.
        </p>
        <p>
          The numbers below come from Finertia&rsquo;s own engine on the same prices. If Yahoo has
          revised a price since, yours can differ in the last digit.
        </p>
      </Section>

      <Section id="step-1" title="1. Backtest one rule">
        <p>
          The rule: own Reliance while its price is above its 200-day average, step aside when it
          falls below. Open it and press <strong>Run backtest</strong>.
        </p>
        <Open to={courseLink("dashboard", "sma200")}>Open the 200-day rule</Open>
        <Expect>
          ₹1 lakh became <strong>{lakh(base.total_return)}</strong> over {base.trades} trades, with a
          worst fall of {pct(base.max_drawdown)}. Simply holding Reliance turned the same ₹1 lakh
          into <strong>{lakh(FIG.holding_total_return)}</strong>.
        </Expect>
        <Question>the rule made money. Did it do its job?</Question>
      </Section>

      <Section id="step-2" title="2. Ask whether it is real">
        <p>
          On the same page, open the <strong>Validation</strong> tab. It splits the ten years into
          an earlier and a later part, and asks five questions of the rule.
        </p>
        <Expect>
          <strong>
            &ldquo;{checks(v)} checks passed&rdquo;, {v.badge}
          </strong>
          . The earlier part made {pct(v.earlier)}; the later part {pct(v.later)}. It held up on{" "}
          {v.splits_held} of {v.splits} rolling splits, and against holding it lost{" "}
          {pct(v.vs_holding_a_year).replace("−", "")} a year.
        </Expect>
        <p>
          A rule that made money in the years you looked at first and nothing afterwards is the
          most common result in backtesting. The later part is the only one that is evidence.
        </p>
        <Question>would you keep this rule? What is the one reason that settles it?</Question>
      </Section>

      <Section id="step-3" title="3. Try it on fifty stocks">
        <p>
          One stock is one draw. The Scan page runs the same rule on every stock in today&rsquo;s
          Nifty 50 and counts how often it beat simply holding that stock.
        </p>
        <Open to={courseLink("scan", "sma200")}>Open Scan with the 200-day rule</Open>
        <Expect>
          It made money on {base.today.made_money} of {base.today.ran}, but{" "}
          <strong>
            beat holding the stock on {base.today.beats_holding} of {base.today.tested_against_holding}
          </strong>
          ; chance alone would give about {luck(base.today.expected_by_chance)}.
        </Expect>
        <p>
          Test enough stocks and a few pass by luck, which is why the luck count sits beside the
          result. Beating it is the bar, not reaching zero.
        </p>
        <Question>why did holding win on nearly every stock in this list?</Question>
      </Section>

      <Section id="step-4" title="4. Use the stocks of the time">
        <p>
          Today&rsquo;s Nifty 50 is a list of companies that did well enough to be in it today. Under
          the result, press <strong>Scan the members at the time instead</strong>. Each company is
          then tested only while it was actually in the index, including the ones that later left.
        </p>
        <Expect>
          {base.members.ran} stocks ran and {base.members.skipped} were skipped.{" "}
          <strong>
            Beat holding the stock on {base.members.beats_holding} of {base.members.tested_against_holding}
          </strong>
          ; chance alone would give about {luck(base.members.expected_by_chance)}. It made money on{" "}
          {base.members.made_money}.
        </Expect>
        <Question>what is wrong with testing on today&rsquo;s list?</Question>
      </Section>

      <Section id="step-5" title="5. Test a rule of your own">
        <p>
          <strong>Write your rule down before you run anything.</strong> Changing it after you see
          a result fits it to these years, which is exactly what step 2 caught. Then open the
          200-day rule again, change the Entry and Exit boxes, and run the same four tests.
        </p>
        <p>No rule of your own? Two common ones, already set up:</p>
        <ul className="list-disc pl-5 flex flex-col gap-1">
          <li>
            <Link to={courseLink("dashboard", "rsi_dip")} className={LINK}>Buy the dip</Link>: enter
            when RSI (14 days) is below 30, exit when it is above 50.
          </li>
          <li>
            <Link to={courseLink("dashboard", "breakout")} className={LINK}>Breakout</Link>: enter at
            the highest close of 50 days, exit at the lowest close of 20 days.
          </li>
        </ul>
        <div className="overflow-x-auto">
          <table className="text-sm w-full" data-testid="scorecard">
            <thead>
              <tr>
                <th className={TH}>Test</th>
                {ex.map((k) => (
                  <th key={k} className={TH}>{R[k].label}</th>
                ))}
              </tr>
            </thead>
            <tbody className="font-mono tabular-nums">
              <tr>
                <td className={`${TD} font-sans`}>₹1 lakh became (holding: {lakh(FIG.holding_total_return)})</td>
                {ex.map((k) => <td key={k} className={TD}>{lakh(R[k].total_return)}</td>)}
              </tr>
              <tr>
                <td className={`${TD} font-sans`}>Validation</td>
                {ex.map((k) => (
                  <td key={k} className={TD}>
                    {checks(R[k].validation)}, {R[k].validation.badge}
                  </td>
                ))}
              </tr>
              <tr>
                <td className={`${TD} font-sans`}>Earlier part → later part</td>
                {ex.map((k) => (
                  <td key={k} className={TD}>
                    {pct(R[k].validation.earlier)} → {pct(R[k].validation.later)}
                  </td>
                ))}
              </tr>
              <tr>
                <td className={`${TD} font-sans`}>Today&rsquo;s Nifty 50: beat holding</td>
                {ex.map((k) => (
                  <td key={k} className={TD}>
                    {R[k].today.beats_holding} of {R[k].today.tested_against_holding} (luck {luck(R[k].today.expected_by_chance)})
                  </td>
                ))}
              </tr>
              <tr>
                <td className={`${TD} font-sans`}>Members at the time: beat holding</td>
                {ex.map((k) => (
                  <td key={k} className={TD}>
                    {R[k].members.beats_holding} of {R[k].members.tested_against_holding} (luck {luck(R[k].members.expected_by_chance)})
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
        <p>
          A rule earns a closer look only if it beats holding <em>and</em> beats the luck count on
          the members of the time. None of these three does. Buy the dip beat holding on{" "}
          {R.rsi_dip.members.beats_holding} stocks where luck alone gives about{" "}
          {luck(R.rsi_dip.members.expected_by_chance)}, and none survived the correction for testing
          many stocks at once. That is what luck looks like, and it is the normal result.
        </p>
        <p data-testid="scorecard-button-note">
          Signed in, you can skip the copying. Run a backtest of your rule on an Indian stock in the
          workspace and press <strong>Scorecard for this rule</strong>: it fills these same lines for
          that rule and stock in one go, plus the cost headroom from step 6. It uses 1 validation
          and 1 run. The two Nifty 50 lines describe the rule across the list, not the one stock.{" "}
          <Link to={courseLink("dashboard", "sma200")} className={LINK}>
            Open the 200-day rule in the workspace
          </Link>
          .
        </p>
        <Question>fill in a column for your own rule. Does it clear both bars?</Question>
      </Section>

      <Section id="step-6" title="6. Ask how wrong the cost could be">
        <p>
          Back on the backtest result, find the <strong>Cost tolerance</strong> box. The breakeven
          is the charge per trade at which the rule&rsquo;s yearly return falls to zero.
        </p>
        <Expect>
          The 200-day rule assumes {bps(base.cost.assumed)} and breaks even at{" "}
          {bps(base.cost.breakeven)}: <strong>{base.cost.headroom.toFixed(1)}× headroom</strong>. Buy the
          dip has {R.rsi_dip.cost.headroom.toFixed(1)}×, the breakout {R.breakout.cost.headroom.toFixed(1)}×.
        </Expect>
        <p>
          Rules that trade a few times a year could pay ten times the assumed cost and still make
          money, so cost is not why they lose to holding. It is different for a rule that trades
          every few days.{" "}
          <Link to={courseLink("dashboard", "rsi_fast")} className={LINK}>Try one</Link>: RSI (2 days)
          below 10 in, above 70 out. It makes {R.rsi_fast.trades} trades, ₹1 lakh becomes{" "}
          {lakh(R.rsi_fast.total_return)}, and the headroom is{" "}
          <strong>{R.rsi_fast.cost.headroom.toFixed(1)}×</strong>: at the assumed cost it already loses
          money.
        </p>
        <p data-testid="compare-note">
          To compare the 200-day rule with the 2-day RSI rule, press <strong>Scorecard for this rule</strong> on
          the 200-day run, then <strong>Keep to compare</strong>, run the second rule and press Scorecard
          again: the two cards show side by side. It uses one validation per card, and the kept card is
          lost on a reload.
        </p>
        <Question>which number in that box would worry you, and why?</Question>
      </Section>

      <Section id="step-7" title="7. See the same trap on 500 stocks">
        <p>
          Start with your own two scans from step 4. Put them side by side and today&rsquo;s list
          looks kinder to the rule.
        </p>
        <Expect>
          <p>The 200-day rule, {PERIOD}, the same set-up as step 4:</p>
          <div className="grid grid-cols-2 gap-x-4 gap-y-1 my-2" data-testid="step7-compare">
            <div className="min-w-0">
              <p className="font-medium">Today&rsquo;s list</p>
              <p>
                Made money on <strong className="whitespace-nowrap">{base.today.made_money} of {base.today.ran}</strong>
              </p>
              <p>
                Median Sharpe <strong>{base.today.median_sharpe.toFixed(2)}</strong>
              </p>
            </div>
            <div className="min-w-0">
              <p className="font-medium">Members at the time</p>
              <p>
                Made money on <strong className="whitespace-nowrap">{base.members.made_money} of {base.members.ran}</strong>
              </p>
              <p>
                Median Sharpe <strong>{base.members.median_sharpe.toFixed(2)}</strong>
              </p>
            </div>
          </div>
          <p className="text-graphite" data-testid="step7-caveat">
            This is a hint, not the measurement. In the second scan each company is scored only
            while it was in the index, so the stocks cover different periods. The paper&rsquo;s
            measurement below changes only the list.
          </p>
        </Expect>
        <p>
          Finertia&rsquo;s <Link to="/writeup/paper" className={LINK}>working paper</Link> measures
          the same effect on the Nifty 500 with nothing but the list changed: from 2015 to 2025 an
          equal-weight portfolio of today&rsquo;s list returned 24.22% a year, the companies actually
          in the index at each point 13.45%. <strong>The shortcut adds 10.8 points a year</strong> (95%
          range 8.7 to 13.2).
        </p>
        <p>That gap is two mistakes added together:</p>
        <ul className="list-disc pl-5 flex flex-col gap-1">
          <li>
            Companies that left the index are missing from today&rsquo;s list: <strong>6.2 points a
            year</strong>.
          </li>
          <li>
            Companies are counted before they joined, often just after a strong run:{" "}
            <strong>4.6 points a year</strong>.
          </li>
        </ul>
        <p>It is not only a Nifty 500 effect. The same shortcut, both portfolios equal-weight:</p>
        <ul className="list-disc pl-5 flex flex-col gap-1" data-testid="step7-indices">
          <li>
            Nifty 500, equal-weight, 2015–2025: <strong>10.8 points a year</strong> (95% range 8.7 to
            13.2)
          </li>
          <li>
            Nifty 50, equal-weight, May 2016 – Dec 2025: <strong>7.1 points a year</strong> (95% range
            4.5 to 10.2)
          </li>
        </ul>
        <p>
          The two cover different years, so they are not an exact like-for-like pair. The paper
          explains both in{" "}
          <Link to="/writeup/paper#it-is-not-just-the-nifty-500" className={LINK}>
            It is not just the Nifty 500
          </Link>
          .
        </p>
        <Question>
          a website shows a strategy tested on &ldquo;the Nifty 50 stocks&rdquo; over ten years.
          What is the first thing you ask?
        </Question>
        <details className="sheet px-4 py-3 text-sm text-foreground" data-testid="step7-answer">
          <summary className="cursor-pointer font-medium text-pencil">
            Show one answer (try your own first)
          </summary>
          <p className="mt-2">
            Which list: the members today, or at the time? If today&rsquo;s, how were companies that
            left handled?
          </p>
        </details>
      </Section>

      <Section id="checklist" title="The checklist to keep">
        <p>Before believing any backtest, Finertia&rsquo;s or anyone else&rsquo;s:</p>
        <ol className="list-decimal pl-5 flex flex-col gap-1.5" data-testid="course-checklist">
          {checklist(true).map(([q]) => (
            <li key={q}>{q}</li>
          ))}
        </ol>
        <p>
          The same six questions sit under every Validation result. A rule that passes all six
          has passed a test of the past, and only that.
        </p>
      </Section>
    </>
  );
}
