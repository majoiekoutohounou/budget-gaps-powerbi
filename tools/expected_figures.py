"""Recalculate the figures of the report in Python, with the same rules.

python tools/expected_figures.py file.csv   (export of the source with all its columns)
"""
import json
import sys

import pandas as pd

ACCOUNTING = ["Functional Allocations", "Other Exp Adj-Top Level", "Other Exp Adjustments", "Reimbursable Overhead"]
STEADY, FLOOR = 5, 1e6  # months out of 6 in the same direction, and dollars


def load(path):
    d = pd.read_csv(path)
    d = d[(d.expense_type == "NREIMB") & (d.type == "Total Expenses Before Non-Cash Liability Adjs.")]
    d = d.assign(m=d.month.str[:7], budget=d.amount.where(d.scenario != "Actual", 0), actual=d.amount.where(d.scenario == "Actual", 0))
    g = d.groupby(["m", "agency", "general_ledger"], as_index=False)[["budget", "actual"]].sum()
    return g.assign(gap=g.budget - g.actual)


def sign(x):
    return (x > 0) - (x < 0)


def kind(gaps, budgets):
    """What the last 6 months say about a line."""
    total = sum(gaps)
    if not any(budgets):
        return "No budget"
    if abs(total) < FLOOR:
        return "Small"
    return "Steady" if sum(sign(v) == sign(total) for v in gaps) >= STEADY else "Swings"


def windows(g):
    months, out = sorted(g.m.unique()), []
    for (agency, item), t in g[~g.general_ledger.isin(ACCOUNTING)].groupby(["agency", "general_ledger"]):
        t = t.set_index("m").reindex(months).fillna(0)
        gap, budget = list(t.gap), list(t.budget)
        for i in range(5, len(months)):
            nxt = sum(gap[i + 1:i + 4]) if i + 3 < len(months) else None
            total = sum(gap[i - 5:i + 1])
            out.append((months[i], agency, item, kind(gap[i - 5:i + 1], budget[i - 5:i + 1]), total, None if nxt is None else sign(nxt) == sign(total)))
    return pd.DataFrame(out, columns=["m", "agency", "item", "kind", "six_months", "held"])


def figures(g):
    months, mil = sorted(g.m.unique()), lambda x: round(float(x) / 1e6, 1)
    last, year = months[-1], months[-1][:4]
    ytd = lambda y: g[(g.m >= f"{y}-01") & (g.m <= f"{y}-{last[5:]}")]
    now, w = ytd(year), windows(g)
    pay, ot = now[now.general_ledger == "Payroll"], now[now.general_ledger == "Overtime"]
    test = w[w.held.notna()]
    rate = lambda k: [round(100 * test[test.kind == k].held.astype(float).mean(), 1), int((test.kind == k).sum())]
    live = w[w.m == last].merge(now.groupby(["agency", "general_ledger"]).gap.sum().rename("ytd").reset_index(), left_on=["agency", "item"], right_on=["agency", "general_ledger"])
    top = live[live.kind.isin(["Steady", "Swings", "No budget"])].assign(a=lambda t: t.ytd.abs()).nlargest(12, "a")
    return {"months": len(months), "last": last, "payroll_gap": mil(pay.gap.sum()), "overtime_gap": mil(ot.gap.sum()), "net": mil(pay.gap.sum() + ot.gap.sum()),
            "overtime_pct": round(100 * ot.gap.sum() / ot.budget.sum(), 1), "all_expenses_gap": mil(now.gap.sum()), "all_expenses_budget": mil(now.budget.sum()),
            "by_year": {y: [mil(ytd(y)[ytd(y).general_ledger == i].gap.sum()) for i in ("Payroll", "Overtime")] for y in sorted({m[:4] for m in months})},
            "nyct": [mil(x[x.agency == "NYCT"].gap.sum()) for x in (pay, ot)], "steady_held": rate("Steady"), "swings_held": rate("Swings"),
            "live": live.kind.value_counts().to_dict(), "top": [[r.agency, r.item, r.kind, mil(r.ytd)] for r in top.itertuples()]}


if __name__ == "__main__":
    print(json.dumps(figures(load(sys.argv[1])), indent=1))
