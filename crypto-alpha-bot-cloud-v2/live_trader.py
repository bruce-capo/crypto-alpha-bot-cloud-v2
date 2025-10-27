
import os, time, math, yaml, pandas as pd
from datetime import datetime
from utils.trading import make_exchange, place_order
from utils.indicators import ema, vwap, atr, rvol
from utils.market import best_spread_bps, depth_within_band_usd
from utils.alerts import notify
LOG='out/live.log'; PID='out/live.pid'; PRIORITY_FILE='out/priority.csv'; os.makedirs('out', exist_ok=True)
def log(cfg, msg):
    ts=datetime.now().strftime('%Y-%m-%d %H:%M:%S'); line=f'[{ts}] {msg}'; print(line, flush=True); open(LOG,'a').write(line+'\n'); notify(cfg, line)
def load_cfg(): return yaml.safe_load(open('config.yaml'))
def fetch_5m(ex, symbol, limit=240):
    try:
        o=ex.fetch_ohlcv(symbol, timeframe='5m', limit=limit)
        import pandas as pd
        df=pd.DataFrame(o, columns=['ts','open','high','low','close','volume']); df['timestamp']=pd.to_datetime(df['ts'], unit='ms')
        return df.set_index('timestamp')[['open','high','low','close','volume']].astype(float)
    except Exception: return None
def entry_signal_ema_rvol_vwap(df, cfg):
    c=df['close']; 
    if len(c) < 60: return False
    from utils.indicators import ema, vwap, rvol
    efast=ema(c, cfg['strategy']['ema_fast']); eslow=ema(c, cfg['strategy']['ema_slow']); vw=vwap(df)
    cross_up=(efast.iloc[-1] > eslow.iloc[-1]) and (efast.iloc[-2] <= eslow.iloc[-2]); bias=c.iloc[-1] >= vw.iloc[-1]; trend_up=c.iloc[-1] > c.iloc[-2] > c.iloc[-3]
    rvol_val=rvol(df, cfg['strategy']['rvol_window'])
    return bool(cross_up and bias and trend_up and (rvol_val >= cfg['strategy']['rvol_min']))
def exit_logic(df, pos, cfg):
    c=df['close']; from utils.indicators import atr; a=atr(df, cfg['strategy']['atr_window']).iloc[-1]
    if not a or math.isnan(a): a=c.iloc[-1]*0.003
    entry=pos['entry']; price=c.iloc[-1]
    tp=entry+cfg['strategy']['atr_mult_tp']*a; sl=entry-cfg['strategy']['atr_mult_sl']*a
    trail_new=max(pos.get('trail', entry), price-cfg['strategy']['trail_atr_mult']*a); pos['trail']=trail_new
    if price <= trail_new: return 'trail'
    if price >= tp: return 'tp'
    if price <= sl: return 'sl'
    if (len(c)-pos['bar_entry']) >= cfg['strategy']['max_bars_in_trade']: return 'time'
    return None
def read_priority():
    try: return pd.read_csv(PRIORITY_FILE)
    except Exception: return pd.DataFrame(columns=['exchange','symbol'])
def consume_priority(sym):
    try:
        df=read_priority()
        if df.empty: return
        df=df[~(df['symbol']==sym)]; df.to_csv(PRIORITY_FILE, index=False)
    except Exception: pass
def main():
    cfg=load_cfg(); live=cfg.get('live', {})
    top_n=int(live.get('top_n',3)); poll_s=int(live.get('poll_seconds',20)); dry_run=bool(live.get('dry_run',True))
    max_positions=int(live.get('max_concurrent_positions',2)); max_spread_bps=float(live.get('max_spread_bps',8))
    min_depth=float(live.get('min_order_book_depth_usd',50000)); min_notional=float(live.get('min_order_notional',20))
    ex_cache={}; positions={}; open(PID,'w').write(str(os.getpid())); log(cfg, f'Live trader up | dry_run={dry_run} topN={top_n}')
    import pandas as pd
    def read_watchlist_topN(path, N):
        try: return pd.read_csv(path).sort_values('score', ascending=False).head(N).copy()
        except Exception: return pd.DataFrame()
    while True:
        try:
            wl=read_watchlist_topN('out/watchlist.csv', top_n); pri=read_priority()
            if not pri.empty:
                log(cfg, f'priority queue: {len(pri)} item(s)'); pri_pairs=set(pri['symbol'].tolist())
                wl=pd.concat([pri.merge(wl, on=['exchange','symbol'], how='left'), wl[~wl['symbol'].isin(pri_pairs)]], ignore_index=True)
            if wl.empty: log(cfg, 'no watchlist rows; run scanner'); time.sleep(poll_s); continue
            venues=set(wl['exchange'].astype(str).values)
            for v in list(venues):
                if v not in ex_cache:
                    acc=cfg.get('accounts',{}).get(v,{'id':v,'apiKey':'','secret':''}); ex_cache[v]=make_exchange(acc['id'], acc.get('apiKey',''), acc.get('secret',''))
            for sym, pos in list(positions.items()):
                ex=ex_cache.get(pos['exchange']); 
                if not ex: continue
                df=fetch_5m(ex, sym, 240)
                if df is None or df.empty: log(cfg, f'pos check skip {sym}: no data'); continue
                reason=exit_logic(df, pos, cfg)
                if reason:
                    res=place_order(ex, sym, 'sell', pos['qty'], dry_run=dry_run); pl=(df['close'].iloc[-1]-pos['entry'])*pos['qty']
                    log(cfg, f'[EXIT {reason.upper()}] {sym} qty={pos['qty']:.6f} entry={pos['entry']:.4f} px={df['close'].iloc[-1]:.4f} PnL≈{pl:.2f} res={res.get('id','ok')}')
                    positions.pop(sym, None)
            openable=max(0, max_positions - len(positions))
            if openable == 0: time.sleep(poll_s); continue
            for _, row in wl.iterrows():
                if openable <= 0: break
                ex_id=str(row['exchange']); sym=row['symbol']; ex=ex_cache.get(ex_id)
                if not ex: continue
                try: ob=ex.fetch_order_book(sym, limit=25)
                except Exception: log(cfg, f'book fail {ex_id} {sym}'); continue
                spread=best_spread_bps(ob)
                if spread > max_spread_bps: log(cfg, f'skip {sym}: spread {spread:.1f} bps > {max_spread_bps}'); continue
                depth=depth_within_band_usd(ob, band_bps=100)
                if depth < min_depth: log(cfg, f'skip {sym}: depth ${depth:,.0f} < ${min_depth:,.0f}'); continue
                df=fetch_5m(ex, sym, 240)
                if df is None or df.empty: log(cfg, f'skip {sym}: no candles'); continue
                if not entry_signal_ema_rvol_vwap(df, cfg): continue
                entry=float(df['close'].iloc[-1]); from utils.indicators import atr; a=atr(df, cfg['strategy']['atr_window']).iloc[-1]
                if not a or __import__('math').isnan(a): a=entry*0.003
                alloc_notional=float(10000.0 / max(1, top_n))
                if alloc_notional < min_notional: continue
                qty=alloc_notional / max(1e-9, entry)
                res=place_order(ex, sym, 'buy', qty, dry_run=dry_run); positions[sym]={'exchange': ex_id, 'qty': qty, 'entry': entry, 'bar_entry': len(df['close']), 'trail': entry - 1.0 * a}
                try: dfp=read_priority(); dfp=dfp[dfp['symbol']!=sym]; dfp.to_csv(PRIORITY_FILE, index=False)
                except Exception: pass
                log(cfg, f'[ENTRY] {ex_id} {sym} qty={qty:.6f} entry={entry:.4f} spread={spread:.1f}bps depth=${depth:,.0f} res={res.get('id','ok')}')
                openable -= 1
            time.sleep(poll_s)
        except KeyboardInterrupt: log(cfg, 'KeyboardInterrupt → stopping'); break
        except Exception as e: log(cfg, f'error: {e}'); time.sleep(poll_s)
if __name__=='__main__': main()
