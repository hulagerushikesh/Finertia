/**
 * Title, description and share card for each public page.
 *
 * Link-preview crawlers (LinkedIn, X, WhatsApp, Slack) read the HTML and never
 * run the app, so without this every route shares index.html's card. The build
 * (vite.config.js) writes one copy of index.html per entry here, as
 * dist/<name>.html with the entry's tags swapped in, and vercel.json routes
 * each path to its copy; the app inside is identical. The pages set the same
 * title on the tab once the app is running (usePageTitle).
 *
 * Plain data and string functions only: vite.config.js imports this file in
 * Node, before any alias or browser global exists.
 */
import { PAIRS, STOCKS, STOCK_PERIOD, STRATEGY_LABEL, STRATEGY_TOTALS, ofThree, percent, signed } from "./stockMeta.js";

const SITE = "https://finertia.hulage.in";

/** index.html's own title, which every other route keeps. */
export const DEFAULT_TITLE = "Finertia — Test a trading idea before you risk money on it";
const CARD = { image: `${SITE}/og.png`, imageAlt: "Finertia — Test a trading idea before you risk money on it." };

export const PAGE_META = {
  demo: {
    name: "A real result",
    path: "/demo",
    title: "Momentum on Apple, 2019–2024: a real result · Finertia",
    ogTitle: "A real backtest, and whether it holds up.",
    description:
      "A momentum rule on Apple, 2019–2024: the equity curve, drawdowns and returns, then the validation checks that ask whether it was skill or luck. No account needed.",
    ...CARD,
  },
  limits: {
    name: "Limits",
    path: "/limits",
    title: "Limits · Finertia",
    ogTitle: "Free to use, with fair-use limits.",
    description:
      "Finertia is a free, non-commercial personal project: no plans, no card, no ads. The monthly fair-use limits that keep it running for everyone.",
    ...CARD,
  },
  privacy: {
    name: "Privacy",
    path: "/privacy",
    title: "Privacy · Finertia",
    ogTitle: "What Finertia keeps about you, and why.",
    description:
      "What Finertia stores (your email, your saved runs, usage counts), what it never collects, and how to download or delete it all.",
    ...CARD,
  },
  terms: {
    name: "Terms",
    path: "/terms",
    title: "Terms of use · Finertia",
    ogTitle: "Terms of use.",
    description:
      "Finertia is a free research tool, not investment advice. Prices from Yahoo Finance, for personal, non-commercial use.",
    ...CARD,
  },
  docs: {
    name: "How it works",
    path: "/docs",
    title: "How it works · Finertia",
    ogTitle: "How Finertia computes every number, and where it can mislead you.",
    description:
      "Every number is computed by hand-written pandas and numpy, with no backtesting library. What those computations do, and where they can mislead you.",
    ...CARD,
  },
  support: {
    name: "Support",
    path: "/support",
    title: "Support · Finertia",
    ogTitle: "When something goes wrong.",
    description:
      "The common errors written out with what actually causes them, and how to reach a person when yours isn't listed.",
    ...CARD,
  },
  writeup: {
    name: "The write-up",
    path: "/writeup",
    type: "article",
    published: "2026-09-15",
    modified: "2026-10-07",
    title: "The best-looking strategy was the worst on new data · Finertia",
    ogTitle: "The best-looking strategy was the worst on new data.",
    description:
      "Three trading rules on Apple, 2018–2024. The one that looked best on the years it was tuned on lost money on the years it never saw. Every figure re-run and checked by a script.",
    image: `${SITE}/og-writeup.png`,
    imageAlt:
      "Sharpe ratios on AAPL 2018–2024. Momentum 0.95 tuned, −0.30 on new data; MACD 0.51, −0.30; Bollinger 0.56, 1.17.",
  },
  "writeup-nifty": {
    name: "The Nifty 50 study",
    path: "/writeup/nifty-50",
    type: "article",
    published: "2026-11-04",
    title: "Of 129 Nifty strategies, four survived honest testing · Finertia",
    ogTitle: "Of 129 Nifty strategies, four survived honest testing.",
    description:
      "Momentum, MACD and Bollinger on the Nifty 50 as it stood in 2011, after costs, judged on years they never saw. Four passed every check, all on stocks that had collapsed.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "writeup-paper": {
    name: "The paper",
    path: "/writeup/paper",
    type: "article",
    published: "2026-12-23",
    modified: "2026-12-24",
    title: "Today's index list made Indian stocks look 11 points a year better · Finertia",
    ogTitle: "Testing on today's Nifty 500 list adds about 11 points a year.",
    description:
      "A working paper in plain words: survivorship and look-ahead bias in Indian and US stock backtests, measured with point-in-time index lists and NSE's own price files.",
    ...CARD,
  },
  strategies: {
    name: "Strategies",
    path: "/strategies",
    title: "Three trading strategies, backtested honestly · Finertia",
    ogTitle: "Three ordinary strategies, and what validation said about them.",
    description:
      "Momentum, MACD and Bollinger bands: the exact rule each one trades, its parameters, and how it held up on data it was never tuned on.",
    ...CARD,
  },
  "strategy-momentum": {
    name: "Momentum",
    path: "/strategies/momentum",
    type: "article",
    published: "2026-10-24",
    title: "Momentum strategy: the exact rule and an honest backtest · Finertia",
    ogTitle: "Momentum: the best-looking rule, until new data.",
    description:
      "The momentum rule with a moving-average trend filter, written out exactly: its parameters, the grid validation sweeps, and how it did on AAPL on years it never saw.",
    ...CARD,
  },
  "strategy-macd": {
    name: "MACD",
    path: "/strategies/macd",
    type: "article",
    published: "2026-10-24",
    title: "MACD crossover strategy: the exact rule and an honest backtest · Finertia",
    ogTitle: "MACD crossover: the rule, and what validation said.",
    description:
      "The MACD crossover rule written out exactly: its three averages, the grid validation sweeps, and how it did on AAPL on years it was never tuned on.",
    ...CARD,
  },
  "strategy-bollinger": {
    name: "Bollinger bands",
    path: "/strategies/bollinger",
    type: "article",
    published: "2026-10-24",
    title: "Bollinger band strategy: the exact rule and an honest backtest · Finertia",
    ogTitle: "Bollinger bands: fading extremes, tested out of sample.",
    description:
      "The Bollinger-band mean-reversion rule written out exactly: its window and band width, the grid validation sweeps, and how it did on AAPL on years it never saw.",
    ...CARD,
  },
  // One page per pair of strategies, from the same results as the stock pages.
  ...Object.fromEntries(
    PAIRS.map(({ slug, a, b, wins, path, label }) => [
      `compare-${slug}`,
      {
        name: label,
        path,
        type: "article",
        published: "2026-10-25",
        title: `${label}: ${STOCKS.length} stocks backtested, ${STOCK_PERIOD.years} · Finertia`,
        ogTitle: `${label}: which one held up on ${STOCKS.length} stocks?`,
        description:
          `At default settings ${STRATEGY_LABEL[a]} had the higher Sharpe ratio on ${wins[a]} of ${STOCKS.length} ` +
          `US and Indian stocks, ${STRATEGY_LABEL[b]} on ${wins[b]}. Tuned and then scored on years they never saw, ` +
          `${STRATEGY_LABEL[a]} held up on ${STRATEGY_TOTALS[a].held_up} and ${STRATEGY_LABEL[b]} on ${STRATEGY_TOTALS[b].held_up}.`,
        // The scoreboard as a card (backend/scripts/build_stock_cards.py).
        image: `${SITE}/og/compare-${slug}.png`,
        imageAlt: `${label} on ${STOCKS.length} stocks, ${STOCK_PERIOD.years}: the scoreboard`,
      },
    ])
  ),
  learn: {
    name: "Learn",
    path: "/learn",
    title: "Learn backtesting: overfitting, lookahead bias, walk-forward · Finertia",
    ogTitle: "Before you trust a backtest.",
    description:
      "Short answers to the questions that decide whether a backtest is worth anything: overfitting, lookahead bias, walk-forward validation, the Sharpe ratio and the permutation test.",
    ...CARD,
  },
  "learn-walk-forward-validation": {
    name: "Walk-forward validation",
    path: "/learn/walk-forward-validation",
    type: "article",
    published: "2026-10-24",
    title: "Walk-forward validation for trading strategies, explained · Finertia",
    ogTitle: "Walk-forward validation, and why one split can lie.",
    description:
      "Choose parameters on the past, score them on what came after. How walk-forward validation works, the purge gap at the split, and why one split is not enough.",
    ...CARD,
  },
  "learn-backtest-overfitting": {
    name: "Backtest overfitting",
    path: "/learn/backtest-overfitting",
    type: "article",
    published: "2026-10-24",
    title: "How to tell if a backtest is overfit · Finertia",
    ogTitle: "How to tell if a backtest is overfit.",
    description:
      "Four checks for an overfit trading strategy: walk-forward, the deflated Sharpe ratio, the probability of backtest overfitting and a permutation test, with a real example.",
    ...CARD,
  },
  "learn-lookahead-bias": {
    name: "Lookahead bias",
    path: "/learn/lookahead-bias",
    type: "article",
    published: "2026-10-24",
    title: "Lookahead bias in backtesting: the one-day shift · Finertia",
    ogTitle: "Lookahead bias: the one-day shift that invents returns.",
    description:
      "Lookahead bias is a backtest trading on information it could not have had. The one-line bug behind most of it, its quieter forms, and how to check your own results.",
    ...CARD,
  },
  "learn-sharpe-ratio": {
    name: "Sharpe ratio",
    path: "/learn/sharpe-ratio",
    type: "article",
    published: "2026-10-24",
    title: "Sharpe ratio for backtests: what it measures, when it misleads · Finertia",
    ogTitle: "The Sharpe ratio: what it measures and when it misleads.",
    description:
      "What the Sharpe ratio measures, what a good one looks like on daily data, and four ways it flatters a backtest: short periods, parameter sweeps, fat tails and in-sample numbers.",
    ...CARD,
  },
  "learn-permutation-test": {
    name: "Permutation test",
    path: "/learn/permutation-test",
    type: "article",
    published: "2026-10-24",
    title: "Permutation test for trading strategies: skill or exposure? · Finertia",
    ogTitle: "The permutation test: skill, or just time in the market?",
    description:
      "Shuffle a strategy's positions 500 times and see whether its real timing beats random timing. How the permutation test works, how to read its p-value, and its limits.",
    ...CARD,
  },
  "learn-nifty-50-strategies-vs-buy-and-hold": {
    name: "Nifty 50 strategies vs buy-and-hold",
    path: "/learn/nifty-50-strategies-vs-buy-and-hold",
    type: "article",
    published: "2026-11-21",
    title: "Do trading strategies beat buy-and-hold on the Nifty 50? · Finertia",
    ogTitle: "Do trading strategies beat buy-and-hold on the Nifty 50?",
    description:
      "Momentum, MACD and Bollinger bands backtested on 43 Nifty 50 stocks, 2011–2025, after costs. Scored on years they were never tuned on, 15 of 129 beat holding the stock.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "learn-survivorship-bias-nifty-50": {
    name: "Survivorship bias on the Nifty 50",
    path: "/learn/survivorship-bias-nifty-50",
    type: "article",
    published: "2026-11-21",
    title: "Survivorship bias: why backtesting today's Nifty 50 misleads · Finertia",
    ogTitle: "Survivorship bias: why backtesting today's Nifty 50 misleads",
    description:
      "The same backtest on the 2011 Nifty 50 and on today's list, 2011–2025. Holding today's members shows a median Sharpe of 0.51; the real 2011 list, 0.28.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "learn-bollinger-bands-nifty-50": {
    name: "Bollinger Bands on Nifty 50 stocks",
    path: "/learn/bollinger-bands-nifty-50",
    type: "article",
    published: "2026-11-21",
    title: "Bollinger Bands strategy backtest on Nifty 50 stocks, 2011–2025 · Finertia",
    ogTitle: "Bollinger Bands on Indian stocks: 15 years of backtest results",
    description:
      "A Bollinger Bands strategy backtested on 43 Nifty 50 stocks, 2011–2025, after costs. 18 beat holding on the tuning years, 1 stayed ahead on unseen years, none passed the luck checks.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "learn-how-to-backtest-a-trading-strategy": {
    name: "How to backtest a trading strategy",
    path: "/learn/how-to-backtest-a-trading-strategy",
    type: "article",
    published: "2026-11-21",
    title: "How to backtest a trading strategy without fooling yourself · Finertia",
    ogTitle: "How to backtest a trading strategy without fooling yourself",
    description:
      "Ten steps to an honest backtest: costs, unseen years, survivorship, luck checks. Each shown on a Nifty 50 study where 50 of 129 tests beat holding at first and 4 survived.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "learn-macd-strategy-nifty-50": {
    name: "MACD strategy on Nifty 50 stocks",
    path: "/learn/macd-strategy-nifty-50",
    type: "article",
    published: "2026-11-22",
    title: "MACD strategy backtest on Nifty 50 stocks, 2011–2025 · Finertia",
    ogTitle: "MACD strategy on Indian stocks: what 15 years of Nifty data show",
    description:
      "A MACD crossover backtested on 43 Nifty 50 stocks, 2011–2025, after costs. 15 beat holding on the tuning years, 4 stayed ahead on unseen years, 3 passed the luck checks.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "learn-judge-a-trading-rule": {
    name: "Guided course: judge a trading rule",
    path: "/learn/judge-a-trading-rule",
    type: "article",
    published: "2026-12-29",
    title: "Judge a trading rule in seven steps: a guided backtesting course · Finertia",
    ogTitle: "Judge a trading rule in seven steps",
    description:
      "Seven short exercises on Reliance and a 200-day average rule, each opened in Finertia with one click. It turned ₹1 lakh into ₹3.04 lakh; holding gave ₹6.35 lakh.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  "learn-trading-costs-backtest-india": {
    name: "Trading costs in an Indian backtest",
    path: "/learn/trading-costs-backtest-india",
    type: "article",
    published: "2026-11-22",
    title: "Transaction costs in a backtest: brokerage, STT and tax in India · Finertia",
    ogTitle: "What brokerage and taxes do to a backtest in India",
    description:
      "STT, stamp duty, brokerage and tax on profits in an Indian backtest. On 129 Nifty 50 tests, doubling costs moved the typical unseen-years Sharpe from −0.11 to −0.31.",
    image: `${SITE}/og-writeup-nifty.png`,
    imageAlt:
      "Nifty 50 as of 2011, three strategies on 43 stocks: 129 tested, 50 beat holding on the tuning years, 7 still ahead on unseen years, 4 passed the luck checks.",
  },
  stocks: {
    name: "Stocks",
    path: "/stocks",
    title: `Backtests on ${STOCKS.length} well-known stocks, validated · Finertia`,
    ogTitle: "Three strategies on well-known stocks, tested on data they never saw.",
    description: `Momentum, MACD and Bollinger bands on ${STOCKS.length} US and Indian stocks and indices, ${STOCK_PERIOD.years}: each against buy-and-hold, and each validated on years it was never tuned on.`,
    ...CARD,
  },
  // One page per stock in stockIndex.json (backend/scripts/build_stock_pages.py).
  ...Object.fromEntries(
    STOCKS.map((s) => [
      `stock-${s.slug}`,
      {
        name: s.name,
        path: s.path,
        type: "article",
        published: "2026-10-24",
        title: `${s.label} backtest: momentum, MACD and Bollinger, ${STOCK_PERIOD.years} · Finertia`,
        ogTitle: `${s.label}: three strategies, tested on data they never saw.`,
        description:
          `Holding ${s.name} from ${STOCK_PERIOD.years.replace("–", " to ")} returned ${percent(s.buy_and_hold_return)} ` +
          `(Sharpe ${signed(s.buy_and_hold_sharpe)}). Momentum, MACD and Bollinger bands, validated walk-forward: ` +
          `${ofThree(s.held_up)} held up on years they were never tuned on.`,
        // Its own card (backend/scripts/build_stock_cards.py), from the same results.
        image: `${SITE}/og/stock-${s.slug}.png`,
        imageAlt: `${s.label}: holding it against momentum, MACD and Bollinger bands, ${STOCK_PERIOD.years}`,
      },
    ])
  ),
};

const attr = (s) => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;");
const text = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

/** The tag swaps that turn index.html into one page's shell. */
function swaps(m) {
  const url = `${SITE}${m.path}`;
  return [
    [/<title>[^<]*<\/title>/, `<title>${text(m.title)}</title>`],
    [/(<link rel="canonical" href=")[^"]*/, `$1${url}`],
    [/(name="description"\s+content=")[^"]*/, `$1${attr(m.description)}`],
    [/(property="og:type" content=")[^"]*/, `$1${m.type || "website"}`],
    [/(property="og:title" content=")[^"]*/, `$1${attr(m.ogTitle)}`],
    [/(property="og:description"\s+content=")[^"]*/, `$1${attr(m.description)}`],
    [/(property="og:url" content=")[^"]*/, `$1${url}`],
    [/(property="og:image" content=")[^"]*/, `$1${m.image}`],
    [/(property="og:image:alt" content=")[^"]*/, `$1${attr(m.imageAlt)}`],
    [/(name="twitter:image" content=")[^"]*/, `$1${m.image}`],
    [/(name="twitter:title" content=")[^"]*/, `$1${attr(m.ogTitle)}`],
    [/(name="twitter:description"\s+content=")[^"]*/, `$1${attr(m.description)}`],
  ];
}

const ORG = { "@type": "Organization", name: "Finertia", url: SITE };

/**
 * schema.org data for one page: its breadcrumb trail (Finertia, then any
 * section the path sits under, then the page), and for articles an Article.
 * The site-wide SoftwareApplication stays in index.html.
 */
export function structuredData(m) {
  const sections = m.path.split("/").slice(1, -1).map((seg) => `/${seg}`);
  const trail = [
    { name: "Finertia", path: "/" },
    ...sections.map((path) => ({ name: Object.values(PAGE_META).find((p) => p.path === path).name, path })),
    { name: m.name, path: m.path },
  ];
  const data = [
    {
      "@context": "https://schema.org",
      "@type": "BreadcrumbList",
      itemListElement: trail.map((c, i) => ({ "@type": "ListItem", position: i + 1, name: c.name, item: `${SITE}${c.path}` })),
    },
  ];
  if (m.type === "article") {
    data.push({
      "@context": "https://schema.org",
      "@type": "Article",
      headline: m.ogTitle,
      description: m.description,
      url: `${SITE}${m.path}`,
      mainEntityOfPage: `${SITE}${m.path}`,
      image: m.image,
      datePublished: m.published,
      dateModified: m.modified || m.published,
      author: ORG,
      publisher: ORG,
    });
  }
  return data;
}

/** A JSON-LD script tag; `<` escaped so no string in it can close the tag. */
const ldScript = (data) =>
  `<script type="application/ld+json">${JSON.stringify(data).replace(/</g, "\\u003c")}</script>\n  </head>`;

/**
 * index.html with one page's tags swapped in. Throws when a tag no longer
 * matches: that would silently ship the landing card on this page.
 */
export function shellFor(html, m) {
  for (const [re, to] of swaps(m)) {
    if (!re.test(html)) throw new Error(`no match for ${re} in index.html (${m.path})`);
    html = html.replace(re, to);
  }
  if (!html.includes("</head>")) throw new Error(`no </head> in index.html (${m.path})`);
  return html.replace("</head>", () => ldScript(structuredData(m)));
}
