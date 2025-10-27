
import numpy as np, pandas as pd
def ema(s, span): return s.ewm(span=span, adjust=False).mean()
def vwap(df: pd.DataFrame):
    tp = (df['high'] + df['low'] + df['close']) / 3.0
    pv = tp * df['volume']
    return (pv.cumsum() / (df['volume'].replace(0, np.nan).cumsum())).fillna(method='bfill')
def atr(df: pd.DataFrame, window=14):
    h, l, c = df['high'], df['low'], df['close']; prev_c = c.shift(1)
    tr = np.maximum(h - l, np.maximum((h - prev_c).abs(), (l - prev_c).abs()))
    return tr.rolling(window).mean()
def rvol(df: pd.DataFrame, window=48):
    v = df['volume'].astype(float)
    if len(v) < window: return np.nan
    recent = v.tail(window).mean()
    base   = v.rolling(window*5, min_periods=window).mean().iloc[-1]
    if base and base>0: return float(recent/base)
    return np.nan
def realized_vol(close, window=48):
    if len(close) < window + 1: return np.nan
    rets = np.log(close).diff().dropna(); stdev = rets.tail(window).std()
    return float(stdev * (288 ** 0.5)) if stdev == stdev else np.nan
def pct_change(close, n):
    if len(close) < n + 1: return np.nan
    c0, c1 = float(close.iloc[-n-1]), float(close.iloc[-1])
    if c0 == 0: return np.nan
    return (c1 / c0 - 1.0) * 100.0
def trend_r2(close, span=21):
    if len(close) < span: return np.nan
    y = close.tail(span).values
    x = __import__('numpy').arange(len(y), dtype=float)
    x = (x - x.mean()) / (x.std() + 1e-9); y = (y - y.mean()) / (y.std() + 1e-9)
    slope = (x @ y) / (x @ x + 1e-9); y_hat = slope * x
    ss_res = ((y - y_hat) ** 2).sum(); ss_tot = ((y - y.mean()) ** 2).sum() + 1e-9
    return float(max(0.0, min(1.0, 1.0 - ss_res/ss_tot)))
