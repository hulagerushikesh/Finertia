import React, { useEffect, useState } from "react";
import { getAdminFunnel } from "../api";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const day = (iso) => `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;

/** "3 of 5 (60%)", "—" when nobody yet, "not yet" when no one has had the week. */
export function share(n, of) {
  if (of === 0) return "—";
  return `${n} of ${of} (${Math.round((n / of) * 100)}%)`;
}
export function windowShare({ eligible, returned }) {
  return eligible === 0 ? "not yet" : share(returned, eligible);
}

/**
 * Sign-up to return, by week of sign-up (backend/funnel.py). Phase 2 is done
 * when people who are not friends come back in week 4; this table is how
 * that is read. Built from stored dates only: no cookies, no tracking.
 */
export default function ReturnFunnel() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    getAdminFunnel()
      .then(setData)
      .catch((e) => setError(e.message || "The funnel did not load."));
  }, []);

  return (
    <section className="sheet p-5" aria-label="Sign-up to return">
      <h2 className="text-sm font-semibold text-foreground">Sign-up to return</h2>
      <p className="text-xs text-graphite mt-1 leading-relaxed">
        By the week people signed up (admins left out). &ldquo;Came back&rdquo; is a run on a later day;
        week 2 is days 7&ndash;13 after signing up, week 4 days 21&ndash;27, counted only for people who have
        had the whole week. Visits before sign-up are in Vercel Web Analytics.
      </p>
      {error && <p className="text-sm text-loss mt-3" role="alert">{error}</p>}
      {data && data.weeks.length === 0 && <p className="text-sm text-graphite mt-3">No sign-ups in the last 12 weeks.</p>}
      {data && data.weeks.length > 0 && (
        <div className="overflow-x-auto mt-3">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Signed up, week of</TableHead>
                <TableHead className="text-right">Signed up</TableHead>
                <TableHead className="text-right">Ran something</TableHead>
                <TableHead className="text-right">Came back</TableHead>
                <TableHead className="text-right">Back in week 2</TableHead>
                <TableHead className="text-right">Back in week 4</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {[...data.weeks, { week: "total", ...data.total }].map((r) => (
                <TableRow key={r.week} data-testid="funnel-row" className={r.week === "total" ? "font-medium" : ""}>
                  <TableCell>{r.week === "total" ? "All 12 weeks" : day(r.week)}</TableCell>
                  <TableCell className="text-right font-mono">{r.signed_up}</TableCell>
                  <TableCell className="text-right font-mono">{share(r.ran, r.signed_up)}</TableCell>
                  <TableCell className="text-right font-mono">{share(r.came_back, r.signed_up)}</TableCell>
                  <TableCell className="text-right font-mono">{windowShare(r.week2)}</TableCell>
                  <TableCell className="text-right font-mono">{windowShare(r.week4)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  );
}
