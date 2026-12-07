"""How much does luck matter with identical rules? Many simulated traders run the base Luk-replica
rules but differ only in which of the day's signals they happen to take first (random order instead
of time order). Appended to results/microcap_luk.md by `python -m mdata.microcap.luk_luck`."""
from __future__ import annotations

import random

import numpy as np
import polars as pl

from .analysis import md
from .luk import OUT
from .luk_sim import ACCT, Rule, account, bench, load, trades
from .panel import MC

N = 300


def main() -> None:
    s, mins, daily = load()
    tr = [x for x in trades(s, mins, daily, Rule()) if x["skip"] is None]
    cal_all = pl.read_parquet(MC / "calendar.parquet")["date"].to_list()
    _, ro, bil = bench()
    out = []
    for lab, a, z, kw in (("2025 only, 0.5% risk, 2x margin", 2025, 2025, dict(max_exp=2.0)),
                          ("2025 only, 1% risk, 2x margin", 2025, 2025, dict(risk=0.01, max_exp=2.0)),
                          ("2024 only, 0.5% risk, 2x margin", 2024, 2024, dict(max_exp=2.0)),
                          ("2017-2026, 0.5% risk, 2x margin", 2017, 2026, dict(max_exp=2.0))):
        cal = [d for d in cal_all if a <= d.year <= z and d <= s["edate"].max()]
        sub = [x for x in tr if a <= x["date"].year <= z]
        yrs = (cal[-1] - cal[0]).days / 365.25
        res = []
        for k in range(N):
            rnd = random.Random(k)
            shuffled = [{**x, "emm": rnd.random()} for x in sub]
            c, _ = account(shuffled, cal, ro, bil, **kw)
            res.append((c["eq"][-1] / ACCT) ** (1 / max(yrs, 1)) - 1)
        r = 100 * np.array(res)
        out.append({"traders running identical rules": lab, "runs": N, "median %/yr": round(np.median(r), 1),
                    "10th pct": round(np.percentile(r, 10), 1), "90th pct": round(np.percentile(r, 90), 1),
                    "best": round(r.max(), 1), "worst": round(r.min(), 1), "share positive %": round(100 * (r > 0).mean(), 1)})
    L = ["\n## Luck: the same rules, different signals taken\n",
         f"{N} simulated traders per row. Each follows the base rules exactly, but takes the day's signals in a random "
         "order instead of time order, so when the account is full they end up holding different stocks.\n",
         md(pl.DataFrame(out))]
    OUT.write_text(OUT.read_text() + "\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
