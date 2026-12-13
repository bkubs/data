import polars as pl, numpy as np
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from mdata.studies import wheel as w
from mdata import config as C
w.VARIANTS = {
 "W1 hold to expiry": dict(delta=0.30, take=None, slip=0.03, basis_floor=False),
 "W1 + 50% take": dict(delta=0.30, take=0.5, slip=0.03, basis_floor=False),
 "W1 + 80% take": dict(delta=0.30, take=0.2, slip=0.03, basis_floor=False),
 "W4 hold to expiry": dict(delta=0.30, take=None, slip=0.03, basis_floor=True),
 "W4 + 80% take": dict(delta=0.30, take=0.2, slip=0.03, basis_floor=True),
}
d = pl.read_parquet(C.CLEAN_DIR / "daily.parquet", columns=["date","ticker","type","close","adv20"])
top = d.filter(pl.col("date")==date(2024,12,12), pl.col("type")=="CS", pl.col("close")>=20, ~pl.col("ticker").is_in(list(w.EXCLUDE))).sort("adv20",descending=True)["ticker"].head(40).to_list()
unds = w.ETFS + top
px = pl.read_parquet(C.CLEAN_DIR/"daily_long.parquet",columns=["date","ticker","close","div","ret_tr","vol60"]).filter(pl.col("ticker").is_in(unds),pl.col("date").is_between(w.START,w.END)).rename({"vol60":"vol"})
cal = sorted(px.filter(pl.col("ticker")=="SPY")["date"].to_list())
y = pl.read_parquet(C.REF_DIR/"treasury_yields.parquet").select("date","yield_3_month").sort("date")
rf = {a:(b or 0)/100/252 for a,b in pl.DataFrame({"date":cal}).join_asof(y,on="date",strategy="backward").iter_rows()}
rfa = np.array([rf[x] for x in cal])
bh = {}
for u in unds:
    r = pl.DataFrame({"date":cal}).join(px.filter(pl.col("ticker")==u).select("date","ret_tr"),on="date",how="left")["ret_tr"].fill_null(0).to_numpy().copy(); r[0]=0
    bh[u] = 1e5*np.cumprod(1+r)
rows=[]; per={}
for name,v in w.VARIANTS.items():
    with ThreadPoolExecutor(16) as ex: res = dict(zip(unds, ex.map(lambda u: w.sleeve(u,px,cal,rf,v), unds)))
    legs = sum(len(res[u][1]) for u in unds)
    for lab,us in (("40 stocks",top),("SPY+QQQ+IWM",w.ETFS)):
        rows.append({"variant":name,"sleeves":lab,**w.metrics(sum(res[u][0] for u in us),rfa),"legs_per_und":round(sum(len(res[u][1]) for u in us)/len(us),1)})
    per[name] = {u: round(((res[u][0][-1]/1e5)**(252/(len(cal)-1))-1)*100,1) for u in unds}
for lab,us in (("40 stocks",top),("SPY+QQQ+IWM",w.ETFS)):
    rows.append({"variant":"Buy & hold","sleeves":lab,**w.metrics(sum(bh[u] for u in us),rfa),"legs_per_und":0.0})
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_width_chars(200)
t = pl.DataFrame(rows).sort("sleeves", maintain_order=True); print(t)
p = pl.DataFrame({"und":unds, **{k:[per[k][u] for u in unds] for k in per}, "buy_hold":[round(((bh[u][-1]/1e5)**(252/(len(cal)-1))-1)*100,1) for u in unds]})
print("80% take beats hold (W1):", (p["W1 + 80% take"]>p["W1 hold to expiry"]).sum(), "of", p.height, "| (W4):", (p["W4 + 80% take"]>p["W4 hold to expiry"]).sum())
print("wheel W1 beats B&H:", (p["W1 hold to expiry"]>p["buy_hold"]).sum(), "| W4 beats B&H:", (p["W4 hold to expiry"]>p["buy_hold"]).sum())
from mdata.studies import common
open("results/wheel_profit_take.md","w").write("# Wheel: profit-take comparison (post hoc, user request)\n\n"+common.to_markdown(t)+"\n\n## CAGR % per underlying\n\n"+common.to_markdown(p))
