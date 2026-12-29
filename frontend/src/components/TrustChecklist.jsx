import React from "react";
import { Link } from "react-router-dom";

/**
 * Six questions to ask of any backtest, Finertia's or anyone else's, with
 * where on the site each one is answered. It sits under the validation
 * results because that is where a reader decides whether to believe a
 * number; the checks above answer two of the six, and the rest live on the
 * results card and the Scan page. Wording matches planning/USER-LESSONS.md.
 *
 * A checklist for judging, not a recommendation: it never says a rule is
 * worth trading, and the last line says a pass describes the past.
 */
export function checklist(fixed) {
  return [
    ["Was the rule written down before the test, or tuned on these years?", "Only you know this one."],
    ["Does it beat simply holding, not just make money?", fixed ? "“Against holding” above." : "“Whole grid” above."],
    ["Does it hold up in the later part it was not built on?", "“Unseen data” above."],
    ["Across many stocks, does it beat the count luck alone would give?", "The Scan page."],
    ["Were the stocks the ones in the index at the time, not today’s winners?", "Scan’s “members at the time” lists."],
    ["How much higher could costs be before it stops making money?", "“Cost tolerance” on the results."],
  ];
}

export default function TrustChecklist({ fixed = false }) {
  return (
    <section className="sheet px-5 py-4 sm:px-6" aria-labelledby="trust-checklist-heading" data-testid="trust-checklist">
      <h3 id="trust-checklist-heading" className="eyebrow mb-3">
        Before you trust any backtest
      </h3>
      <ol className="flex flex-col gap-2 text-sm text-foreground list-decimal pl-5 max-w-prose">
        {checklist(fixed).map(([q, where]) => (
          <li key={q} className="leading-relaxed">
            {q} <span className="text-graphite text-xs">{where}</span>
          </li>
        ))}
      </ol>
      <p className="text-2xs text-graphite mt-3 leading-relaxed max-w-prose">
        A rule that passes all six has passed a test of the past. It is still not a forecast.{" "}
        <Link to="/learn/judge-a-trading-rule" className="text-pencil hover:underline">
          Take the seven-step course
        </Link>
      </p>
    </section>
  );
}
