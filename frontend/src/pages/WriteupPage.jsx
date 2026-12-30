import React, { useEffect, useMemo } from "react";
import { Link, useLocation } from "react-router-dom";
import { Rise } from "../components/motion";
import { Block, inline, parse, slug } from "../lib/markdown";
// Each page IS its Markdown file — the same file its reproduce script checks —
// so what is published cannot drift from what was verified.
import writeup from "../../../planning/write-up.md?raw";
import nifty from "../../../planning/research/nifty-write-up.md?raw";
import niftyGrid from "../../../planning/research/nifty-grid.svg?url";
import paper from "../../../planning/research/paper-summary.md?raw";
// Bundled with the build, so the PDF served is the one this commit compiled.
import paperPdf from "../../../planning/research/paper/main.pdf?url";
import { usePageTitle } from "../hooks/usePageTitle";

// Keyed as in PAGE_META. `images` maps the file names the Markdown uses.
const ESSAYS = {
  writeup: { source: writeup, images: {} },
  "writeup-nifty": { source: nifty, images: { "nifty-grid.svg": niftyGrid } },
  "writeup-paper": { source: paper, images: {}, pdf: paperPdf, eyebrow: "Working paper, in plain words" },
};

export default function WriteupPage({ name = "writeup" }) {
  const { source, images, pdf, eyebrow = "Research write-up" } = ESSAYS[name];
  const blocks = useMemo(() => parse(source), [source]);

  usePageTitle(name);

  // A link such as /writeup/paper#it-is-not-just-the-nifty-500 lands on that
  // heading. The page is loaded on demand, so the browser's own jump to the
  // hash finds nothing; this runs once the headings are in the page, on a
  // direct load and on in-app navigation. Without a hash nothing moves.
  const { hash } = useLocation();
  useEffect(() => {
    if (!hash) return undefined;
    let id;
    try {
      id = decodeURIComponent(hash.slice(1));
    } catch {
      return undefined;
    }
    const frame = requestAnimationFrame(() => {
      document.getElementById(id)?.scrollIntoView({ block: "start" });
    });
    return () => cancelAnimationFrame(frame);
  }, [hash, name]);

  // Title, then the italic meta line, then the body. The "Draft N, date" line
  // is for the repo; the page shows its date and its proof instead.
  const [title, meta, ...body] = blocks;
  const sections = body.filter((b) => b.type === "h" && b.level === 2);
  const metaText = meta?.text?.replace(/^_|_$/g, "") ?? "";
  const dated = metaText.match(/(\d{1,2} \w{3} \d{4})/)?.[1];

  return (
    <article className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
      <Rise>
        <header className="mb-10">
          <p className="eyebrow mb-4">{eyebrow}{dated ? ` · ${dated}` : ""}</p>
          <h1 className="font-display text-display-md font-semibold tracking-tight text-foreground text-balance">
            {inline(title.text, "t")}
          </h1>
          {pdf ? (
            <p className="text-sm text-faint leading-relaxed mt-5 max-w-prose">
              Every number on this page is the paper's own, checked against it by a test in the
              repository.{" "}
              <a href={pdf} target="_blank" rel="noreferrer" className="text-pencil underline underline-offset-2">
                Read the full paper (PDF)
              </a>
              . Not investment advice.
            </p>
          ) : (
            <p className="text-sm text-faint leading-relaxed mt-5 max-w-prose">
              Every number on this page is re-run and checked by a script in the repository. Try the
              same set-up yourself on the <Link to="/demo" className="text-pencil underline underline-offset-2">demo</Link> or
              the dashboard.
            </p>
          )}
        </header>
      </Rise>

      <nav aria-label="Contents" className="mb-10 border-y border-border py-5">
        <p className="eyebrow mb-3">Contents</p>
        <ol className="sm:columns-2 gap-x-8 text-sm">
          {sections.map((s, i) => (
            <li key={s.text} className="break-inside-avoid mb-1.5">
              <a href={`#${slug(s.text)}`} className="text-graphite hover:text-pencil transition-colors rounded-sm">
                <span className="font-mono text-2xs text-faint mr-3">{String(i + 1).padStart(2, "0")}</span>
                {s.text}
              </a>
            </li>
          ))}
        </ol>
      </nav>

      <div className="flex flex-col gap-4 text-[0.98rem]">
        {body.map((b, i) => (
          <Block key={i} block={b} index={i} images={images} />
        ))}
      </div>
    </article>
  );
}
