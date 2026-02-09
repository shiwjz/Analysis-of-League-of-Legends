import os
import pandas as pd

PROJECT_ROOT = "/Users/min/Analysis-of-League-of-Legends"
IN_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "player_match.csv")
OUT_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "champion_difficulty_index.csv")

df = pd.read_csv(IN_PATH)
df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
df = df.sort_values("game_datetime").reset_index(drop=True)

rows = []

for champ, g in df.groupby("champion"):
    g = g.reset_index(drop=True)
    n = len(g)
    if n < 5:
        continue  # 표본 너무 적은 챔피언 제외

    early = g.iloc[:3]
    late = g.iloc[3:]  # 4판 이후를 숙련 구간으로

    early_kda = early["kda"].mean()
    late_kda = late["kda"].mean()

    early_win = early["win"].mean()
    late_win = late["win"].mean()

    difficulty_score = (late_kda - early_kda) + (late_win - early_win)

    rows.append({
        "champion": champ,
        "games": n,
        "early_avg_kda": round(early_kda, 3),
        "late_avg_kda": round(late_kda, 3),
        "early_win_rate": round(early_win, 3),
        "late_win_rate": round(late_win, 3),
        "difficulty_score": round(difficulty_score, 3)
    })

out = pd.DataFrame(rows)
out = out.sort_values("difficulty_score", ascending=False)

out.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")

print(f"Saved -> {OUT_PATH}")
print(out.head(10))


