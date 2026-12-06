"""Insider events vs. a buy-and-hold benchmark of same-day, same-liquidity-tier stocks (explore).
Usage: PYTHONPATH=. python mdata/studies/insider_bench.py"""
import polars as pl, math
from mdata.studies import insider as I
from mdata import config as C
d=pl.read_parquet(C.CLEAN_DIR/'daily_long.parquet',columns=['ticker','date','day_idx','close','close_adj','adv20','type']).with_columns(pl.col('day_idx').cast(pl.Int64))
tier=lambda c: c.cut([5e6,2e7,1e8],labels=["$1-5M","$5-20M","$20-100M",">=$100M"]).cast(pl.Utf8)
lo,hi=I.PERIODS['explore']; sig=I.signals(I.purchases())
evs={n:I.returns(I.map_tickers(sig[n].filter(pl.col('filing_date').is_between(lo,hi)),d),d).with_columns(pl.col('size').cast(pl.Utf8)) for n in ['ALL','VALUE','CLUSTER','CEO_CFO']}
days=pl.concat([e.select('e') for e in evs.values()]).unique()
u=d.filter(pl.col('type').is_in(I.EQUITY),pl.col('close')>=2,pl.col('adv20')>=1e6).join(days,left_on='day_idx',right_on='e',how='inner').with_columns(size=tier(pl.col('adv20')))
s=d.select('ticker',pl.col('day_idx').alias('k'),pl.col('close_adj').alias('cx')).sort('k')
pl.Config.set_tbl_rows(30); pl.Config.set_tbl_width_chars(220); pl.Config.set_tbl_cols(12)
rows=[]
for h in (20,60):
    k=u.select('ticker','day_idx','size','close_adj',(pl.col('day_idx')+h).alias('k')).sort('k')
    x=k.join_asof(s,on='k',by='ticker',strategy='backward').with_columns(bh=(pl.col('cx')/pl.col('close_adj')-1).clip(-1,3))
    bench=x.group_by('day_idx','size').agg(pl.col('bh').mean().alias('bench'))
    for n,ev in evs.items():
        spy=d.filter(pl.col('ticker')=='SPY').select('day_idx',pl.col('close_adj').alias('spy'))
        y=ev.join(spy.rename({'day_idx':'e','spy':'s0'}),on='e').join(spy.select((pl.col('day_idx')-h).alias('e'),pl.col('spy').alias('s1')),on='e')\
           .with_columns(raw=(pl.col(f'abn_{h}')+(pl.col('s1')/pl.col('s0')-1)).clip(-1,3)).join(bench,left_on=['e','size'],right_on=['day_idx','size'],how='left')\
           .with_columns(ex=pl.col('raw')-pl.col('bench')).drop_nulls('ex')
        mo=y.group_by('month').agg((pl.col('ex')-pl.col('rt_cost')).mean().alias('m'))
        rows.append({'signal':n,'h':h,'events':y.height,'raw_bp':round(y['raw'].mean()*1e4),'bench_bp':round(y['bench'].mean()*1e4),'excess_bp':round(y['ex'].mean()*1e4),
                     'median_excess':round(y['ex'].median()*1e4),'net_bp':round((y['ex']-y['rt_cost']).mean()*1e4),'t_net':round(mo['m'].mean()/mo['m'].std()*math.sqrt(mo.height),2)})
print(pl.DataFrame(rows).sort('signal','h'))
