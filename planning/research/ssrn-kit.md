# SSRN posting kit

Everything the SSRN submission form asks for, ready to paste. The author posts
the paper; nothing here is submitted automatically. Planned posting: the week of
11 January 2027 (decision D-0019).

The paper is frozen (decision D-0068). Post exactly this file:

- `planning/research/paper/main.pdf`, 14 pages
- sha256 `1c5eb6dd53bf22309ea206cf31bc08aa9fb3e00d7414048e42a070cb28c00218`

Form steps below follow SSRN's own guide to its new submission form
(Elsevier support, "Introducing the NEW SSRN Submission Form"). The guide gives
no character limit for the title or abstract, only that "there is limited
space"; a short abstract is included in case the full one is refused.

## Before you start (one time)

1. Make an SSRN account with the name exactly as on the PDF: **Rushikesh Hulage**.
2. Optional but worth it: a free ORCID iD (orcid.org), added to the SSRN profile.
   It links this paper to anything you post later.
3. Know that **SSRN no longer offers private posting**: once approved, the paper
   is public. You can remove it later, and SSRN takes no copyright.

## Step 1 — Upload

- Upload `main.pdf` (only PDFs are accepted).
- Content Format: **Paper**
- Content Type: **Preprint** (SSRN then gives it a free preprint DOI)

## Step 2 — Key details

SSRN tries to read the title and abstract out of the PDF. **Replace what it
extracts with the text below**: PDF extraction turns "official" into "oﬀicial"
(a joined-letter glyph) and may break lines.

**Title** (one line):

```
When Today's Index List Writes History: Survivorship and Look-Ahead Bias in Indian and US Equity Backtests
```

**Abstract** (paste as one paragraph; 267 words, about 1,600 characters):

```
Backtests are often run on the current members of an index, held back through history. Using point-in-time Nifty 500 membership checked against archived official lists, and total returns built from every NSE daily price file since November 2014, I measure what this shortcut costs. Over 2015–2025 it overstates an equal-weight portfolio by 10.8 percentage points a year (24.22% against 13.45%; 95% interval [8.7, 13.2]). A Shapley decomposition attributes 6.2 points to survivorship, mostly from companies demoted out of the index rather than ones that stopped trading, and 4.6 points to look-ahead: future members beat the index portfolio by a median of 30.7% in the year before joining. The bias appears in all six Nifty indices tested, from 7.1 points a year for the Nifty 50 to 14.0 for the Nifty Next 50. A plain rule that keeps the 500 most-traded companies, with no reference to NSE's lists, reproduces the gap (11.7 against 10.4 points on the same months), so the bias can be measured in any market with public daily prices, and dropping recent listings from today's list does not remove it. A four-factor model explains only 10% of the Nifty 500 gap, so it shows up as alpha; the same holds for a 4.4-point gap in an equal-weight S&P 500. The shortcut also changes strategy verdicts: in both India and the US it turns a null low-volatility spread into a significant failure. Under traded-value weights, the closest size weighting free Indian data allow, the Nifty 500 gap shrinks to 3.5 points and the mid- and small-cap gaps vanish, so the headline magnitude applies to equal-weight designs.
```

**Short abstract** (use only if the form refuses the full one; 123 words, about 770 characters):

```
Backtests often use an index's current members, held back through history. Using point-in-time Nifty 500 membership and total returns built from every NSE daily price file since November 2014, I find this shortcut overstates an equal-weight portfolio by 10.8 percentage points a year over 2015–2025 (95% interval [8.7, 13.2]): 6.2 points from survivorship and 4.6 from look-ahead. The bias appears in all six Nifty indices tested (7.1 to 14.0 points a year), is reproduced by a plain top-500 traded-value rule, shows up as four-factor alpha in India and in an equal-weight S&P 500, and flips the verdict on a low-volatility strategy in both markets. Under traded-value weights the Nifty 500 gap shrinks to 3.5 points. One command reproduces every number from public data.
```

Every number in both abstracts is the frozen paper's own figure; nothing is
rounded differently.

**Keywords** — type each one and press Enter (do not paste the list at once):

1. survivorship bias
2. look-ahead bias
3. backtesting
4. index membership
5. point-in-time data
6. Indian equities
7. Nifty 500
8. NSE
9. equal-weight portfolios
10. factor models
11. reproducibility

**Date paper was written** (required): **24 December 2026**, the day it was
frozen. The PDF's own date line says "Working paper, January 2027", which is
the month it goes public; both are true.

**Manuscript identification / DOI:** leave empty (no existing DOI).

**Supplemental data:** not needed. The paper's first footnote already links the
public code and data repository, github.com/hulagerushikesh/Finertia.

## Step 3 — Author

- Name: Rushikesh Hulage
- Institution: **Independent researcher** (type it; there is no institution to pick)
- Affiliation role: the closest option to "independent" or "other"
- ORCID: if you made one

## Step 4 — Classification (at least 1, at most 7)

Search for these in the form and pick the closest matches. The exact eJournal
names differ slightly from these search words, so choose by the description
shown when you hover:

1. asset pricing / capital markets — the paper's home topic
2. emerging markets finance — India
3. portfolio and investment management — backtests and strategy tests
4. financial econometrics / empirical methods — bootstrap, decomposition
5. market efficiency / anomalies — the strategy-verdict results

Five is enough; adding all seven spreads it thinner, not wider.

**JEL codes** (appear once a finance classification is picked; press Enter
after each):

| Code | Topic | Why |
|---|---|---|
| G11 | Portfolio choice; investment decisions | backtested portfolios |
| G12 | Asset pricing | factor-model alpha |
| G14 | Information and market efficiency; event studies | look-ahead and event-time returns |
| G15 | International financial markets | India and the US |
| C58 | Financial econometrics | the measurement design |
| C15 | Statistical simulation methods | block bootstrap |

## Step 5 — Research integrity

These statements are shown on the public page under the abstract.

- **Funding:** `No external funding.`
- **Conflict of interest:** `The author has no conflicts of interest to declare. The author is not registered with SEBI as an investment adviser or research analyst; this paper is research, not investment advice.`
- **Ethics:** not applicable (no human subjects).
- Tick the box confirming you have the rights to upload the file. You do: the
  paper and code are yours, and the membership data it uses are MIT-licensed;
  no NSE, Yahoo or Tiingo data are inside the PDF beyond reported figures.

## Step 6 — Review and submit

Check before pressing Submit:

- [ ] Title has no line break and no "oﬀ" glyph
- [ ] Abstract is the pasted text, not the extracted one
- [ ] Author name matches the PDF exactly
- [ ] PDF is the frozen one (14 pages; first page says "Working paper, January 2027")
- [ ] Classifications: 5 picked; JEL: 6 entered

SSRN emails you when the paper is posted. Its guide gives no review time.

## After it is posted

1. Send the SSRN link (and DOI, once shown) back here. Then one small change
   adds it to Finertia's paper page and the repository README; the paper page
   currently serves its own copy of the PDF.
2. Revisions: upload a new version from "My Papers" on SSRN. Under the freeze,
   only typo fixes go in before then.
3. Sharing is yours to do. A three-line note you can use when you share the link:

> I measured how much using today's index list inflates Indian backtests:
> about 10.8 points a year for an equal-weight Nifty 500 over 2015–2025, split
> into survivorship and look-ahead, with the same pattern in the S&P 500.
> Working paper, code and data steps to reproduce it: <SSRN link>

The note uses no forecast or advice wording, in line with the SEBI rule.
