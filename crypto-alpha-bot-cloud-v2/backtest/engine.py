
import math, pandas as pd, ccxt
from utils.indicators import ema, vwap, atr, rvol
def fetch_history(ex, symbol, tf='5m', since_ms=None, limit=20000):
    data=[]; 
    while True:
        o = ex.fetch_ohlcv(symbol, timeframe=tf, since=since_ms, limit=min(1000, limit))
        if not o: break
        data.extend(o)
        if len(o) < 1000: break
        since_ms = o[-1][0] + 1
        limit -= len(o)
        if limit <= 0: break
    df = pd.DataFrame(data, columns=['ts','open','high','low','close','volume'])
    df['timestamp'] = pd.to_datetime(df['ts'], unit='ms', utc=True)
    return df.set_index('timestamp')[['open','high','low','close','volume']].astype(float)
def entry_signal_ema_rvol_vwap(df, P):
    c = df['close']
    if len(c) < max(60, P['ema_slow']+5): return False
    efast = ema(c, P['ema_fast']); eslow = ema(c, P['ema_slow']); vw = vwap(df)
    cross_up = (efast.iloc[-1] > eslow.iloc[-1]) and (efast.iloc[-2] <= eslow.iloc[-2])
    bias = c.iloc[-1] >= vw.iloc[-1]; trend_up = c.iloc[-1] > c.iloc[-2] > c.iloc[-3]
    rv = rvol(df, P['rvol_window'])
    return bool(cross_up and bias and trend_up and (rv >= P['rvol_min']))
def run_backtest(ex_id, symbol, start_iso, end_iso, fee_bps=5, tf='5m', params=None, seed_equity=10_000.0):
    P = {'ema_fast':9,'ema_slow':21,'rvol_window':48,'rvol_min':1.5,'atr_window':48,'atr_mult_sl':1.2,'atr_mult_tp':1.5,'trail_atr_mult':1.0,'max_bars_in_trade':60}
    if params: P.update(params)
    ex = getattr(ccxt, ex_id)({'enableRateLimit': True, 'timeout': 10000}); ex.load_markets()
    if symbol not in ex.markets: raise ValueError(f'{symbol} not found on {ex_id}')
    start = int(pd.Timestamp(start_iso, tz='UTC').timestamp()*1000)
    end   = int(pd.Timestamp(end_iso, tz='UTC').timestamp()*1000)
    df = fetch_history(ex, symbol, tf=tf, since_ms=start, limit=50_000)
    if df.empty: return {'trades': pd.DataFrame(), 'equity': pd.DataFrame(), 'stats': {}}
    df = df.loc[(df.index.view('int64')//10**6) <= end]
    equity = seed_equity; bars_in = 0; in_pos = False; entry = qty = 0.0; trail=None; trades=[]
    for i in range(len(df)):
        if i < 60: continue
        window = df.iloc[:i+1]; price = window['close'].iloc[-1]; a = atr(window, P['atr_window']).iloc[-1]
        if not a or math.isnan(a): a = price*0.003
        if in_pos:
            bars_in += 1
            tp = entry + P['atr_mult_tp']*a; sl = entry - P['atr_mult_sl']*a
            trail = max(trail, price - P['trail_atr_mult']*a)
            reason=None
            if price <= trail: reason='trail'
            elif price >= tp: reason='tp'
            elif price <= sl: reason='sl'
            elif bars_in >= P['max_bars_in_trade']: reason='time'
            if reason:
                gross=(price - entry)*qty; fee=(abs(entry)+abs(price))*qty*(fee_bps/10000); pnl=gross-fee; equity+=pnl
                trades.append({'ts': window.index[-1], 'entry':entry, 'exit':price, 'pnl':pnl, 'reason':reason})
                in_pos=False; entry=qty=0.0; trail=None; bars_in=0
        else:
            if entry_signal_ema_rvol_vwap(window, P):
                stop = price - P['atr_mult_sl']*a; per_unit_risk = max(1e-9, price - stop)
                risk_amt = equity*0.0025; qty = max(0.00001, risk_amt/per_unit_risk)
                fee = price*qty*(fee_bps/10000); equity -= fee
                entry=price; trail=price - P['trail_atr_mult']*a; in_pos=True; bars_in=0
    tr = pd.DataFrame(trades)
    if tr.empty: eq = pd.DataFrame({'equity':[seed_equity]}, index=[df.index[0]])
    else:
        equity_points=[]; cur=seed_equity; it=iter(tr.itertuples()); this=next(it,None)
        for ts, px in df['close'].items():
            while this is not None and this.ts <= ts:
                cur += this.pnl; this = next(it, None)
            equity_points.append((ts, cur))
        eq = pd.DataFrame(equity_points, columns=['ts','equity']).set_index('ts')
    stats = {}
    if not tr.empty:
        wins = tr[tr['pnl']>0]; losses = tr[tr['pnl']<=0]
        stats={'trades':int(len(tr)),'win_rate':float(len(wins)/len(tr))*100.0,
               'avg_win':float(wins['pnl'].mean()) if len(wins)>0 else 0.0,
               'avg_loss':float(losses['pnl'].mean()) if len(losses)>0 else 0.0,
               'net_pnl':float(tr['pnl'].sum()),
               'max_drawdown':float((eq['equity'].cummax()-eq['equity']).max()),
               'return_pct':float((eq['equity'].iloc[-1]/seed_equity-1)*100.0)}
    return {'trades':tr,'equity':eq,'stats':stats}
