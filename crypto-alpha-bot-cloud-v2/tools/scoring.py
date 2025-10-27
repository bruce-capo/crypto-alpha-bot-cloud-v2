
import numpy as np, pandas as pd
from utils.indicators import realized_vol, pct_change, trend_r2, ema
DEFAULT_WEIGHTS = { 'mom1h':0.25,'mom4h':0.25,'mom24h':0.10,'liq':0.20,'trend':0.10,'risk_mr':-0.10,'vol':-0.05,'ext':0.15 }
def zscore_distance(close, span=21):
    if len(close) < span + 1: return np.nan
    ref = ema(close, span); d = (close - ref).tail(48)
    return float((d.iloc[-1] - d.mean()) / (d.std() + 1e-9))
def normalize_pos(x, p95):
    if x is None or pd.isna(x): return 0.0
    if p95 <= 0: return 0.0
    return float(max(0.0, min(1.0, x / p95)))
def compute_features(df_5m: pd.DataFrame) -> dict:
    feats = {}; c = df_5m['close'].astype(float)
    feats['mom1h'] = pct_change(c, 12); feats['mom4h'] = pct_change(c, 48); feats['mom24h'] = pct_change(c, 288)
    feats['vol'] = realized_vol(c, window=48); feats['trend'] = trend_r2(c, span=21); feats['mr_z'] = zscore_distance(c, span=21)
    return feats
def composite_score(row, p95_refs, weights=DEFAULT_WEIGHTS, ext_bump=0.0):
    mom1h_n = normalize_pos(abs(row.get('mom1h')), p95_refs.get('mom1h', 1))
    mom4h_n = normalize_pos(abs(row.get('mom4h')), p95_refs.get('mom4h', 1))
    mom24h_n = normalize_pos(abs(row.get('mom24h')), p95_refs.get('mom24h', 1))
    liq_n   = normalize_pos(row.get('volume_q', 0.0), p95_refs.get('volume_q', 1))
    trend_n = max(0.0, min(1.0, row.get('trend', 0.0)))
    mr_pen = min(1.0, abs(row.get('mr_z', 0.0)) / 3.0)
    vol_pen = min(1.0, (row.get('vol', 0.0) or 0.0) / (p95_refs.get('vol', 1) or 1))
    score = (0.25*mom1h_n + 0.25*mom4h_n + 0.10*mom24h_n + 0.20*liq_n + 0.10*trend_n + (-0.10)*mr_pen + (-0.05)*vol_pen + 0.15*(ext_bump/10.0))
    return float(max(0.0, min(100.0, 100.0 * score)))
