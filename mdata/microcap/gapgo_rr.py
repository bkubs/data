"""Stop x target grid (targets 1R / 1.5R / 2R / 3R / none) for the big-gap, no-catalyst short subset
(any float, spike price >= 2x the previous close, no news or 8-K / offering filing, split-audit days
removed), pooled over four entries (E1, E2, E3 5%, E3 20%). The printed output is summarized in
results/microcap_gapgo.md.   python -m mdata.microcap.gapgo_rr"""
import polars as pl, numpy as np, itertools
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(12); pl.Config.set_tbl_width_chars(200)
from mdata.microcap.gapgo import GG
import mdata.microcap.gapgo_short as gs
from mdata.microcap.gapgo_spike import spike_days
from mdata.microcap.split_audit import extra_breaks
sc=pl.read_parquet(GG/"spikes_catalyst.parquet").select("cid","key","catalyst")
s,bars=spike_days()
s=s.join(sc.select("cid","catalyst"),on="cid",how="left").with_columns(pl.col("date").dt.year().alias("y"),(pl.col("spike_px")/pl.col("prev_close")).alias("gapx"))
xb=extra_breaks().select("key","date",pl.lit(True).alias("xb")); s=s.join(sc.select("cid","key"),on="cid").join(xb,on=["key","date"],how="left")
u=s.filter((pl.col("gapx")>=2)&~pl.col("catalyst")&pl.col("xb").is_null())
u2=u.filter(pl.col("spike_mm")>250)
stops=[("pct",0.05),("pct",0.10),("pct",0.15),("pct",0.25),("hod",0)]
tg=[0,1,1.5,2,3]
ents=[("E1",0),("E2",0),("E3",0.05),("E3",0.20)]
def run(U):
    rows=[]
    for ek,x in ents:
        ent=[]
        for r in U.iter_rows(named=True):
            e=gs.find_entry(bars[r["cid"]],r["i"],ek,x)
            if e: ent.append((r,*e))
        for (sk,par),t in itertools.product(stops,tg):
            for r,k,fill,last in ent:
                ex,why,risk,mx=gs.cover(bars[r["cid"]],k,fill,last,sk,par,t)
                rows.append((ek+("" if not x else f" {x:.0%}"),f"{sk} {par:.0%}" if sk=="pct" else "HOD+1%",t,r["y"],fill,ex,why,risk))
    return pl.DataFrame(rows,schema={"entry":pl.Utf8,"stop":pl.Utf8,"tgt":pl.Float64,"y":pl.Int32,"fill":pl.Float64,"exit":pl.Float64,"why":pl.Utf8,"risk":pl.Float64},orient="row")
for name,U in (("up>=100%, no catalyst, any float (split-audit days removed)",u),("... and no spikes in first 10 minutes",u2)):
    T=run(U); print("\n==",name,U.height,"days")
    for scen in ("base","worst"):
        n=gs.net_r(T,scen)
        print(f"\n-- {scen} costs: net R per trade pooled over the 4 entries; (win%/hit-target%) ; 2017-21 | 2022-26")
        g=n.group_by("stop","tgt").agg(pl.len().alias("n"),pl.col("R").mean().alias("R"),
            pl.col("R").filter(pl.col("y")<=2021).mean().alias("a"),pl.col("R").filter(pl.col("y")>=2022).mean().alias("b"),
            (100*(pl.col("net")>0).mean()).alias("win"),(100*(pl.col("why")=="target").mean()).alias("hit"),(100*(pl.col("why")=="stop").mean()).alias("stp")).sort("stop","tgt")
        print(g.with_columns(pl.col(["R","a","b","win","hit","stp"]).round(3)))
    # best 2R rules by entry
    n=gs.net_r(T,"base")
    g=n.filter(pl.col("tgt")==2).group_by("entry","stop").agg(pl.len().alias("n"),pl.col("R").mean().alias("R"),pl.col("R").filter(pl.col("y")<=2021).mean().alias("a"),pl.col("R").filter(pl.col("y")>=2022).mean().alias("b"),(100*(pl.col("why")=="target").mean()).alias("hit")).sort("R",descending=True)
    print("\n2R rules by entry x stop (base):"); print(g.with_columns(pl.col(["R","a","b","hit"]).round(3)).head(20))
