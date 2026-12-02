"""記録間隔を粗くしたときの影響を、10秒間隔の実測データで見積もる。

使い方: python analysis/interval_study.py data/fixed
- A ノイズ / B 10分平均の誤差 / C 日最高・最低の見落とし / D 1分内の変化幅
- 10秒間隔（interval_s==10）の行だけを使う。結果の読み方は docs/data_format.md「記録周期の選び方」。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from loader import load_dir

df = load_dir(sys.argv[1] if len(sys.argv) > 1 else "data/fixed")
df = df[df["interval_s"] == 10][["temp_c", "humidity_pct", "pressure_hpa"]]
# 10秒格子に揃える（欠測は NaN）
df = df[~df.index.duplicated()]
g = df.resample("10s").mean()
print("10秒データ:", df.index.min(), "→", df.index.max(), "行数", len(df))

# A. ノイズ（隣り合う10秒値の差の標準偏差 / √2）
print("\n[A] 10秒値のランダムノイズ（1回の測定の揺らぎ）")
for c, u in [("temp_c", "℃"), ("humidity_pct", "%"), ("pressure_hpa", "hPa")]:
    d = g[c].diff().dropna()
    d = d[d.abs() < d.abs().quantile(0.99)]  # スパイクは除く
    print(f"  {c}: {d.std() / np.sqrt(2):.4f} {u}")

# B. 10分平均の誤差（全10秒値の10分平均を正解にして、間引いたときの差）
print("\n[B] 10分平均の誤差 RMSE（間引き間隔別・位相をすべて試して平均）")
rows = []
for k in [3, 6, 12, 30]:  # 30秒, 60秒, 120秒, 300秒
    err = {c: [] for c in g.columns}
    for off in range(k):
        sub = g.iloc[off::k]
        ref = g.resample("10min").mean()
        est = sub.resample("10min").mean()
        for c in g.columns:
            e = (est[c] - ref[c]).dropna()
            err[c].append(np.sqrt((e ** 2).mean()))
    rows.append((k * 10, *[np.mean(err[c]) for c in g.columns]))
print("  間隔s   気温℃    湿度%    気圧hPa")
for r in rows:
    print(f"  {r[0]:5d}  {r[1]:.4f}  {r[2]:.3f}  {r[3]:.4f}")

# C. 日最高・日最低の見落とし（間引き位相ごとの最大/最小の差）
print("\n[C] 日最高・最低気温の見落とし（10秒値に対する差。位相を変えた最悪値）")
for day, d in g["temp_c"].groupby(g.index.date):
    if d.notna().sum() < 6000:
        continue
    print(f"  {day}: 10秒値 最高{d.max():.2f} 最低{d.min():.2f}")
    for k in [3, 6, 12, 30]:
        mx = [d.iloc[o::k].max() for o in range(k)]
        mn = [d.iloc[o::k].min() for o in range(k)]
        print(f"    {k*10:3d}秒: 最高の見落とし 最大{d.max()-min(mx):.2f}℃ / 最低の見落とし 最大{max(mn)-d.min():.2f}℃")

# D. 短時間の変化: 1分内の気温の幅
print("\n[D] 1分間の中での変化幅（6点の max-min）")
for c, u, th in [("temp_c", "℃", 0.2), ("humidity_pct", "%", 1.0), ("pressure_hpa", "hPa", 0.1)]:
    r = g[c].rolling(6).max() - g[c].rolling(6).min()
    r = r.dropna()
    print(f"  {c}: 中央値{r.median():.3f} 95%点{r.quantile(.95):.3f} 99.9%点{r.quantile(.999):.3f} {u} / {th}{u}超の割合 {(r>th).mean()*100:.2f}%")
