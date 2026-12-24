"""Write the paper's numbers and figure data from planning/research/paper.json
and the Study 8/9 results, so no figure in the paper is typed by hand.

    cd backend && .venv/bin/python scripts/paper_numbers.py

Output: planning/research/paper/numbers.tex (LaTeX macros) and *.dat files
for the figures. Then build the PDF with `tectonic main.tex` in that folder.
"""

from __future__ import annotations

import json
from pathlib import Path

RES = Path(__file__).resolve().parents[2] / "planning" / "research"
DIR = RES / "paper"


def pct(x: float, nd: int = 1) -> str:
    return f"{x * 100:.{nd}f}"


def ci(d: dict, nd: int = 1) -> str:
    return f"[{pct(d['ci95'][0], nd)}, {pct(d['ci95'][1], nd)}]"


def main() -> None:
    p = json.loads((RES / "paper.json").read_text())
    n9 = json.loads((RES / "nse.json").read_text())
    n8 = json.loads((RES / "nifty500.json").read_text())
    pr, rob, lv, lt = p["primary"], p["robustness"], p["leavers"], p["lookahead_by_timing"]
    m: dict[str, str] = {}

    yr = pr["yearly_return"]
    for k, name in (("P0", "Pzero"), ("PS", "PS"), ("PU", "PU"), ("T", "Tlist")):
        m[f"ret{name}"] = pct(yr[k], 2)
    for k, name in (("gap", "Gap"), ("survivorship_shapley", "Surv"), ("lookahead_shapley", "Look"),
                    ("survivorship_path_a", "SurvA"), ("lookahead_path_a", "LookA"),
                    ("survivorship_path_b", "SurvB"), ("lookahead_path_b", "LookB")):
        m[f"val{name}"] = pct(pr[k]["value"])
        m[f"ci{name}"] = ci(pr[k])
    m["shareSurv"] = f"{pr['survivorship_shapley']['value'] / pr['gap']['value'] * 100:.0f}"
    m["shareLook"] = f"{pr['lookahead_shapley']['value'] / pr['gap']['value'] * 100:.0f}"

    c = p["counts"]
    m["nCompanies"] = f"{c['companies']:,}"
    m["nToday"] = str(c["todays_members_in_universe"])
    m["nLeavers"] = str(c["leavers"])
    m["nJoins"] = str(c["joins"])
    m["nExits"] = str(c["exits"])

    for k, name in (("stopped_trading", "Stopped"), ("still_trading", "Still")):
        m[f"n{name}"] = str(lv[k]["companies"])
        m[f"mm{name}"] = f"{lv[k]['member_months']:,}"
        m[f"val{name}"] = pct(lv[k]["survivorship_shapley"]["value"])
        m[f"ci{name}"] = ci(lv[k]["survivorship_shapley"])

    m["cellsRunup"] = f"{lt['within_12_months_before_join']['cells']:,}"
    m["cellsEarlier"] = f"{lt['earlier']['cells']:,}"
    m["cellsFuture"] = f"{lt['future_joiner_cells']:,}"
    m["shareCellsRunup"] = f"{lt['within_12_months_before_join']['cells'] / lt['future_joiner_cells'] * 100:.0f}"
    m["valRunup"] = pct(lt["within_12_months_before_join"]["lookahead"]["value"])
    m["ciRunup"] = ci(lt["within_12_months_before_join"]["lookahead"])
    m["valEarlier"] = pct(lt["earlier"]["lookahead"]["value"])
    m["ciEarlier"] = ci(lt["earlier"]["lookahead"])

    for side in ("joins", "exits"):
        w = p["events"][side]["windows"]
        for key, name in (("-24..-13", "A"), ("-12..-1", "B"), ("0..11", "C"), ("12..23", "D")):
            tag = ("J" if side == "joins" else "X") + name
            m[f"mean{tag}"] = pct(w[key]["mean_cumulative_excess"])
            m[f"med{tag}"] = pct(w[key]["median_cumulative_excess"])
            m[f"t{tag}"] = f"{w[key]['t']:.1f}"
            m[f"n{tag}"] = str(w[key]["events_with_full_window"])

    rk = rob["risk"]
    for k, name in (("P0", "Pzero"), ("T", "Tlist")):
        m[f"vol{name}"] = pct(rk[k]["volatility"])
        m[f"dd{name}"] = pct(-rk[k]["worst_fall"], 0)
        m[f"shz{name}"] = f"{rk[k]['sharpe_rf0']:.2f}"
        m[f"shr{name}"] = f"{rk[k]['sharpe_rf6_5']:.2f}"
        m[f"wealth{name}"] = f"{rk[k]['rupee_became']:.1f}"

    hz = rob["horizon"]
    m["hzShort"] = pct(hz["2016"]["value"])
    m["hzLong"] = pct(hz["2025"]["value"])
    m["hzMax"] = pct(max(v["value"] for v in hz.values()))

    m["covNse"] = pct(n9["coverage"]["nse"], 2)
    m["covYahoo"] = pct(n9["coverage"]["yahoo"], 1)
    m["covLeaversNse"] = pct(n9["coverage"]["leavers"]["nse"], 1)
    m["covLeaversYahoo"] = pct(n9["coverage"]["leavers"]["yahoo"], 1)
    m["agree"] = pct(n9["agreement_with_yahoo"]["within_1_point"], 1)
    m["agreeMonths"] = f"{n9['agreement_with_yahoo']['shared_company_months']:,}"
    m["droppedDays"] = str(n9["coverage"]["dropped_big_moves"])
    m["yahooPit"] = pct(n8["portfolios"]["point_in_time"]["yearly_return"])
    m["yahooGap"] = pct(n8["primary"]["todays_list_minus_point_in_time"]["diff"])

    # Strategies on both lists, India and US (strategies.json).
    st = json.loads((RES / "strategies.json").read_text())
    names = {"momentum": "Momentum (12--1)", "reversal": "Short-term reversal", "low_vol": "Low volatility",
             "high_52w": "52-week high"}
    srows = []
    for mk, label in (("india", "India"), ("us", "US")):
        for k, nm in names.items():
            ls = st[mk][k]["long_short"]
            p0, tl, ds = ls["point_in_time"], ls["todays_list"], ls["distortion"]
            flag = "\\textbf{yes}" if ls["changes_conclusion"] else "no"
            srows.append(f"{label} & {nm} & {pct(p0['yearly'])} ({p0['t']:.2f}) & {pct(tl['yearly'])} ({tl['t']:.2f}) & "
                         f"{pct(ds['yearly'])} {ci(ds)} & {flag} \\\\")
        if mk == "india":
            srows.append("\\midrule")
    m["stratrows"] = "%\n" + "\n".join(srows)
    for mk, tag in (("india", "In"), ("us", "Us")):
        lv = st[mk]["low_vol"]
        m[f"lvBottomPit{tag}"] = pct(lv["legs_yearly"]["point_in_time"]["bottom"])
        m[f"lvBottomToday{tag}"] = pct(lv["legs_yearly"]["todays_list"]["bottom"])
        m[f"lvTopPit{tag}"] = pct(lv["legs_yearly"]["point_in_time"]["top"])
        m[f"lvTopToday{tag}"] = pct(lv["legs_yearly"]["todays_list"]["top"])
        m[f"lvLoDist{tag}"] = pct(lv["long_only"]["distortion"]["yearly"])
        mo = st[mk]["momentum"]["long_only"]
        m[f"momLoDist{tag}"] = pct(mo["distortion"]["yearly"])
        m[f"momLoCi{tag}"] = ci(mo["distortion"])
        m[f"momLoPit{tag}"] = pct(mo["point_in_time"]["yearly"])
        m[f"momLoToday{tag}"] = pct(mo["todays_list"]["yearly"])
    uc = st["us"]["coverage"]
    m["usCompanies"] = str(uc["companies"])
    m["usCovered"] = pct(uc["covered"])
    m["usLeavers"] = pct(uc["leavers"])
    m["usTiingo"] = str(uc["from_tiingo"])
    m["usNever"] = str(len(uc["never_priced"]))
    bd = st["us"]["bound_leavers_at_worst_month"]["low_vol"]["long_short"]
    m["usBoundLvPit"] = pct(bd["point_in_time"]["yearly"])
    m["usBoundLvDist"] = pct(bd["distortion"]["yearly"])

    # Factor attribution (factors.json).
    fa = json.loads((RES / "factors.json").read_text())

    def a_t(r: dict) -> str:
        return f"{pct(r['four']['alpha_yearly'])} ({r['four']['alpha_t']:.2f})"

    grows = []
    parts = {"gap": "Gap ($T-P_0$)", "survivorship": "Survivorship ($PS-P_0$)", "lookahead": "Look-ahead ($T-PS$)"}
    for mk, label in (("india", "India"), ("us", "US")):
        for k, nm in parts.items():
            r = fa[mk]["gap"][k]
            ld = r["four"]["loadings"]
            lds = " & ".join(f"{ld[f]['beta']:.2f}" for f in ("MKT", "SMB", "HML", "MOM"))
            grows.append(f"{label} & {nm} & {pct(r['raw_yearly'])} & {a_t(r)} & {lds} & {r['four']['r2']:.2f} \\\\")
        if mk == "india":
            grows.append("\\midrule")
    m["factorgaprows"] = "%\n" + "\n".join(grows)
    arows = []
    for mk, label in (("india", "India"), ("us", "US")):
        for k, nm in names.items():
            r = fa[mk]["strategies"][k]
            flag = "\\textbf{yes}" if r["changes_alpha_conclusion"] else "no"
            arows.append(f"{label} & {nm} & {a_t(r['point_in_time'])} & {a_t(r['todays_list'])} & "
                         f"{a_t(r['distortion'])} & {flag} \\\\")
        if mk == "india":
            arows.append("\\midrule")
    m["factoralpharows"] = "%\n" + "\n".join(arows)
    for mk, tag in (("india", "In"), ("us", "Us")):
        g = fa[mk]["gap"]
        m[f"faGapRaw{tag}"] = pct(g["gap"]["raw_yearly"])
        m[f"faGapAlpha{tag}"] = pct(g["gap"]["four"]["alpha_yearly"])
        m[f"faGapT{tag}"] = f"{g['gap']['four']['alpha_t']:.1f}"
        m[f"faGapRsq{tag}"] = f"{g['gap']['four']['r2']:.2f}"
        m[f"faGapShare{tag}"] = f"{g['gap']['primary']['share_explained'] * 100:.0f}"
        m[f"faGapMom{tag}"] = f"{g['gap']['four']['loadings']['MOM']['beta']:.2f}"
        m[f"faPzeroAlpha{tag}"] = pct(g["P0_excess"]["four"]["alpha_yearly"])
        m[f"faPzeroT{tag}"] = f"{g['P0_excess']['four']['alpha_t']:.2f}"
        m[f"faTAlpha{tag}"] = pct(g["T_excess"]["four"]["alpha_yearly"])
        m[f"faTT{tag}"] = f"{g['T_excess']['four']['alpha_t']:.2f}"
        lv = fa[mk]["strategies"]["low_vol"]["distortion"]["four"]["loadings"]["MKT"]
        m[f"faLvDistMkt{tag}"] = f"{lv['beta']:.2f}"
        m[f"faLvDistMktT{tag}"] = f"{lv['t']:.2f}"
    m["faGapAlphaUsFive"] = pct(fa["us"]["gap"]["gap"]["ff5_mom"]["alpha_yearly"])

    # Other indices (indices.json).
    ix = json.loads((RES / "indices.json").read_text())
    labels = {"NIFTY50": "Nifty 50", "NIFTYMIDCAP150": "Midcap 150", "NIFTYSMALLCAP250": "Smallcap 250",
              "NIFTY500": "Nifty 500"}
    tags = {"NIFTY50": "Fifty", "NIFTYMIDCAP150": "Mid", "NIFTYSMALLCAP250": "Small", "NIFTY500": "Five"}
    irows = []
    for k, nm in labels.items():
        r = ix["common_window"][k]
        fa4 = r["factor_alpha"]["four"]
        irows.append(f"{nm} & {r['companies']} & {pct(r['yearly_return']['P0'])} & {pct(r['yearly_return']['T'])} & "
                     f"{pct(r['gap']['value'])} {ci(r['gap'])} & {pct(r['survivorship_shapley']['value'])} & "
                     f"{pct(r['lookahead_shapley']['value'])} & {pct(fa4['alpha_yearly'])} ({fa4['alpha_t']:.2f}) & "
                     f"{pct(r['coverage']['leavers'])} \\\\")
        m[f"ixGap{tags[k]}"] = pct(r["gap"]["value"])
        m[f"ixGapCi{tags[k]}"] = ci(r["gap"])
        m[f"ixSurv{tags[k]}"] = pct(r["survivorship_shapley"]["value"])
        m[f"ixLook{tags[k]}"] = pct(r["lookahead_shapley"]["value"])
    mo = ix["more_indices"]
    for pos, (k, nm, tg) in enumerate((("NIFTYNEXT50", "Nifty Next 50", "Next"), ("NIFTY100", "Nifty 100", "Hundred")), 1):
        r = mo["common_window"][k]
        fa4 = r["factor_alpha"]["four"]
        irows.insert(pos, f"{nm} & {r['companies']} & {pct(r['yearly_return']['P0'])} & {pct(r['yearly_return']['T'])} & "
                     f"{pct(r['gap']['value'])} {ci(r['gap'])} & {pct(r['survivorship_shapley']['value'])} & "
                     f"{pct(r['lookahead_shapley']['value'])} & {pct(fa4['alpha_yearly'])} ({fa4['alpha_t']:.2f}) & "
                     f"{pct(r['coverage']['leavers'])} \\\\")
        m[f"ixGap{tg}"] = pct(r["gap"]["value"])
        m[f"ixGapCi{tg}"] = ci(r["gap"])
        m[f"ixGap{tg}Full"] = pct(mo["full_window"][k]["gap"]["value"])
        pr_ = mo["paired"][f"{k}_minus_NIFTY50"]
        m[f"ix{tg}MinusFifty"] = pct(pr_["value"])
        m[f"ix{tg}MinusFiftyCi"] = ci(pr_)
    m["indexrows"] = "%\n" + "\n".join(irows)
    sp = ix["size_pattern"]["smallcap_minus_nifty50"]
    m["ixSmallMinusFifty"] = pct(sp["value"])
    m["ixSmallMinusFiftyCi"] = ci(sp)
    m["ixFiftyFull"] = pct(ix["nifty50_full_window"]["gap"]["value"])
    m["ixFiftyFullCi"] = ci(ix["nifty50_full_window"]["gap"])
    rs = ix["ranse_style_smallcap250"]
    m["ixRanseStyle"] = pct(rs["difference"]["value"])
    m["ixRanseStyleCi"] = ci(rs["difference"])
    m["ixMinLeavers"] = pct(min([ix["common_window"][k]["coverage"]["leavers"] for k in labels]
                                + [mo["common_window"][k]["coverage"]["leavers"] for k in mo["common_window"]]))

    # Traded-value weighting (tvweight.json).
    tw = json.loads((RES / "tvweight.json").read_text())
    trows = []
    for k, nm in labels.items():
        r = tw["common_window"][k]
        ch = r["change_from_equal_weight"]
        trows.append(f"{nm} & {pct(r['equal_weight_gap'])} & {pct(r['yearly_return']['P0'])} & "
                     f"{pct(r['yearly_return']['T'])} & {pct(r['gap']['value'])} {ci(r['gap'])} & "
                     f"{pct(r['survivorship_shapley']['value'])} & {pct(r['lookahead_shapley']['value'])} & "
                     f"{pct(ch['value'])} {ci(ch)} & {r['reading']} \\\\")
        m[f"tvGap{tags[k]}"] = pct(r["gap"]["value"])
        m[f"tvGapCi{tags[k]}"] = ci(r["gap"])
        m[f"tvLook{tags[k]}"] = pct(r["lookahead_shapley"]["value"])
        m[f"tvSurv{tags[k]}"] = pct(r["survivorship_shapley"]["value"])
        m[f"tvTop{tags[k]}"] = f"{r['top10_weight_share_P0'] * 100:.0f}"
    m["tvrows"] = "%\n" + "\n".join(trows)
    nf = tw["nifty500_full"]
    m["tvFullGap"] = pct(nf["gap"]["value"])
    m["tvFullGapCi"] = ci(nf["gap"])
    m["tvFullPzero"] = pct(nf["yearly_return"]["P0"])
    m["tvFullT"] = pct(nf["yearly_return"]["T"])
    rt = tw["ranse_style_smallcap250"]
    m["tvRanse"] = pct(rt["difference"]["value"])
    m["tvRanseCi"] = ci(rt["difference"])

    # Rule-based rebuild (rulebased.json).
    rb = json.loads((RES / "rulebased.json").read_text())
    pr_rb = rb["primary"]
    rrows = []
    for nm, r, joins in (("Rule: top 500 by traded value", pr_rb["rule_based"], rb["joins_per_review"]["rule_based"]),
                         ("Rule with a 600 buffer", rb["buffer_600"], rb["buffer_600"]["joins_per_review"]),
                         ("Real Nifty 500, same months", pr_rb["real_same_months"], rb["joins_per_review"]["real"])):
        rrows.append(f"{nm} & {pct(r['yearly_return']['P0'])} & {pct(r['yearly_return']['T'])} & "
                     f"{pct(r['gap']['value'])} {ci(r['gap'])} & {pct(r['survivorship_shapley']['value'])} & "
                     f"{pct(r['lookahead_shapley']['value'])} & {joins:.0f} \\\\")
    m["rbrows"] = "%\n" + "\n".join(rrows)
    m["rbGap"] = pct(pr_rb["rule_based"]["gap"]["value"])
    m["rbGapCi"] = ci(pr_rb["rule_based"]["gap"])
    m["rbRealGap"] = pct(pr_rb["real_same_months"]["gap"]["value"])
    m["rbRealGapCi"] = ci(pr_rb["real_same_months"]["gap"])
    m["rbDiff"] = pct(pr_rb["real_minus_rule"]["value"])
    m["rbDiffCi"] = ci(pr_rb["real_minus_rule"])
    m["rbReading"] = pr_rb["reading"]
    m["rbSurv"] = pct(pr_rb["rule_based"]["survivorship_shapley"]["value"])
    m["rbLook"] = pct(pr_rb["rule_based"]["lookahead_shapley"]["value"])
    m["rbOverlap"] = f"{rb['overlap_with_real_share'] * 100:.0f}"
    m["rbCompanies"] = f"{rb['universe']['companies']:,}".replace(",", "{,}")
    m["rbJoins"] = f"{rb['joins_per_review']['rule_based']:.0f}"
    m["rbRealJoins"] = f"{rb['joins_per_review']['real']:.0f}"
    m["rbBufGap"] = pct(rb["buffer_600"]["gap"]["value"])
    m["rbBufGapCi"] = ci(rb["buffer_600"]["gap"])
    m["rbBufJoins"] = f"{rb['buffer_600']['joins_per_review']:.0f}"
    sz = rb["size_common_window"]
    m["rbTopFifty"] = pct(sz["rule_top50"]["gap"]["value"])
    m["rbTopFiftyCi"] = ci(sz["rule_top50"]["gap"])
    m["rbSmall"] = pct(sz["rule_ranks_251_500"]["gap"]["value"])
    m["rbSmallCi"] = ci(sz["rule_ranks_251_500"]["gap"])
    m["rbPriceErr"] = pct(rb["price_errors_all_big_moves_dropped"]["gap"]["value"])

    # Who joins (jointype.json).
    jt = json.loads((RES / "jointype.json").read_text())
    jp, jg = jt["primary"], jt["groups"]
    m["jtJoinsNew"] = str(jg["new_listings"]["joins"])
    m["jtJoinsPromo"] = str(jg["promotions"]["joins"])
    m["jtAgeNew"] = f"{jg['new_listings']['median_listing_age_months']:.0f}"
    m["jtAgePromo"] = f"{jg['promotions']['median_listing_age_months']:.0f}"
    m["jtRunNew"] = pct(jg["new_listings"]["runup_12m"]["median_cumulative_excess"])
    m["jtRunNewN"] = str(jg["new_listings"]["runup_12m"]["events_with_full_window"])
    m["jtRunPromo"] = pct(jg["promotions"]["runup_12m"]["median_cumulative_excess"])
    m["jtRunPromoN"] = str(jg["promotions"]["runup_12m"]["events_with_full_window"])
    m["jtLookNew"] = pct(jp["new_listings"]["value"])
    m["jtLookNewCi"] = ci(jp["new_listings"])
    m["jtLookPromo"] = pct(jp["promotions"]["value"])
    m["jtLookPromoCi"] = ci(jp["promotions"])
    m["jtDiff"] = pct(jp["new_minus_promotions"]["value"])
    m["jtDiffCi"] = ci(jp["new_minus_promotions"])
    m["jtShareLook"] = f"{jp['new_listings_share_of_lookahead'] * 100:.0f}"
    m["jtShareJoins"] = f"{jt['share_of_joins_new_listings'] * 100:.0f}"
    m["jtLookNewTwelve"] = pct(jt["other_cuts"]["12"]["new_listings"]["value"])
    m["jtLookNewThirtySix"] = pct(jt["other_cuts"]["36"]["new_listings"]["value"])
    sk = jt["skip_recent_listings"]
    m["jtSkipGap"] = pct(sk["gap_vs_point_in_time"]["value"])
    m["jtSkipGapCi"] = ci(sk["gap_vs_point_in_time"])
    m["jtFullGap"] = pct(sk["full_gap"]["value"])

    lines = ["% Written by backend/scripts/paper_numbers.py from paper.json, strategies.json, factors.json, "
             "indices.json, tvweight.json, rulebased.json and jointype.json; do not edit."]
    lines += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in m.items()]
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / "numbers.tex").write_text("\n".join(lines) + "\n")

    # Robustness table rows.
    rows = [("Primary (monthly rebalance)", pr)]
    names = [("rebalance_quarterly", "Quarterly rebalance"), ("rebalance_yearly", "Yearly rebalance"),
             ("stopped_member_month_return_-30pct", "Stopped member-month at $-30\\%$"),
             ("stopped_member_month_return_-100pct", "Stopped member-month at $-100\\%$"),
             ("winsorised_1_99", "Returns winsorised at 1/99\\%"),
             ("net_of_costs", "Net of trading costs")]
    rows += [(label, rob[k]) for k, label in names]
    for b in ("3", "12"):
        rows.append((f"Bootstrap block {b} months", {**rob["block_length"][b], "yearly_return": pr["yearly_return"]}))
    tex = []
    for label, d in rows:
        y = d["yearly_return"]
        tex.append(f"{label} & {pct(y['P0'])} & {pct(y['T'])} & {pct(d['gap']['value'])} {ci(d['gap'])} & "
                   f"{pct(d['survivorship_shapley']['value'])} {ci(d['survivorship_shapley'])} & "
                   f"{pct(d['lookahead_shapley']['value'])} {ci(d['lookahead_shapley'])} \\\\")
    # A macro, not an \input file: \input inside a tabular breaks \bottomrule.
    with (DIR / "numbers.tex").open("a") as fh:
        fh.write("\\newcommand{\\robustrows}{%\n" + "\n".join(tex) + "}\n")

    for side in ("joins", "exits"):
        rowsd = ["month cumulative"] + [f"{r['month']} {r['cumulative'] * 100:.3f}" for r in p["events"][side]["monthly"]]
        (DIR / f"event_{side}.dat").write_text("\n".join(rowsd) + "\n")
    rowsh = ["year gap lo hi"] + [f"{y} {v['value'] * 100:.2f} {v['ci95'][0] * 100:.2f} {v['ci95'][1] * 100:.2f}"
                                  for y, v in hz.items()]
    (DIR / "horizon.dat").write_text("\n".join(rowsh) + "\n")
    print(f"wrote {len(m)} numbers to {DIR / 'numbers.tex'}")


if __name__ == "__main__":
    main()
