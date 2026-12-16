"""Robustness check for the big-gap, no-catalyst short results (gapgo_catalyst.py): do they survive
removing days flagged by the split audit, spikes that are already there at the first 4:00-4:10
prints (possible unrecorded splits or overnight news the feeds missed), and early-morning spikes?
Output is appended to results/microcap_gapgo.md.   python -m mdata.microcap.gapgo_catalyst_robust"""
import io, contextlib
import polars as pl, numpy as np
from mdata.microcap.gapgo import OUT
from mdata.microcap.gapgo import GG
import mdata.microcap.gapgo_short as gs
from mdata.microcap.gapgo_spike import spike_days
from mdata.microcap.split_audit import extra_breaks
sc=pl.read_parquet(GG/"spikes_catalyst.parquet").select("cid","key","gapx","catalyst","shares")
s,bars=spike_days()
s=s.join(sc.select("cid","key","catalyst"),on="cid",how="left").with_columns(pl.col("date").dt.year().alias("y"),(pl.col("spike_px")/pl.col("prev_close")).alias("gapx"))
xb=extra_breaks().select("key","date",pl.lit(True).alias("xb"))
s=s.join(xb,on=["key","date"],how="left").with_columns(pl.col("xb").is_not_null().alias("xb"))
base=(pl.col("gapx")>=2)&~pl.col("catalyst")
subsets={"up>=100%, no catalyst (as before)":base,
 "  excl. split-audit flagged days":base&~pl.col("xb"),
 "  excl. spikes in first 10 min (>4:10)":base&~pl.col("xb")&(pl.col("spike_mm")>250),
 "  only spikes 5:00 or later":base&~pl.col("xb")&(pl.col("spike_mm")>=300),
 "  only spikes 7:00 or later":base&~pl.col("xb")&(pl.col("spike_mm")>=420),
 "  only first-10-min spikes":base&(pl.col("spike_mm")<=250)}
rules=[("E2",0,"pct",0.15,2),("E2",0,"pct",0.25,1),("E3",0.05,"pct",0.25,1),("E3",0.20,"hod",0,1),("E1",0,"pct",0.25,1)]
buf = io.StringIO()
def P(*a):
    print(*a); buf.write(" ".join(str(x) for x in a)+"\n")
for name,f in subsets.items():
    u=s.filter(f); P(f"\n{name}: {u.height} days ({u.filter(pl.col('y')<=2021).height} in 2017-21)")
    for ek,x,sk,par,tg in rules:
        rows=[]
        for r in u.iter_rows(named=True):
            e=gs.find_entry(bars[r["cid"]],r["i"],ek,x)
            if not e: continue
            k,fill,last=e
            ex,why,risk,mx=gs.cover(bars[r["cid"]],k,fill,last,sk,par,tg)
            rows.append((r["y"],fill,ex,why,risk))
        t=pl.DataFrame(rows,schema=["y","fill","exit","why","risk"],orient="row")
        for scen in ("base","worst"):
            n=gs.net_r(t,scen)
            a=n.filter(pl.col("y")<=2021); b=n.filter(pl.col("y")>=2022)
            P(f"   {ek}{'' if not x else f' {x:.0%}'} {sk}{par:.0%} t{tg} {scen:5s} trades {n.height:4d} (22-26: {b.height:3d})  R 17-21 {a['R'].mean():+.3f}  R 22-26 {b['R'].mean():+.3f}  net% {100*n['net'].mean():+.2f}")

OUT.write_text(OUT.read_text() + "\n### Robustness: any float, spike up >= 100%, no catalyst, base and worst costs (R per trade)\n\n```\n" + buf.getvalue() + "```\n")
