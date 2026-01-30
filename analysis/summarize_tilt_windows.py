import os
import pandas as pd

PROJECT_ROOT = "/Users/min/Analysis-of-League-of-Legends"
IN_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "player_match_with_tilt.csv")
OUT_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "tilt_summary.csv")

LOSING_STREAK_N = 3
WINDOW = 3  # 전/후 몇 게임 볼지

df = pd.read_csv(IN_PATH)
df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
df = df.sort_values("game_datetime").reset_index(drop=True)

# 연패 시작점 찾기: streak_len == LOSING_STREAK_N 이면서 L
start_idxs = df.index[(df["streak_type"] == "L") & (df["streak_len"] == LOSING_STREAK_N)].tolist()

summaries = []

def safe_mean(s):
    return float(pd.to_numeric(s, errors="coerce").mean())

for start in start_idxs:
    # 연패 구간의 실제 시작 인덱스(3연패 기준이면 start-2가 연패 첫판)
    losing_start = start - (LOSING_STREAK_N - 1)

    # 연패가 어디까지 이어지는지 찾기
    end = start
    while end + 1 < len(df) and df.loc[end + 1, "streak_type"] == "L":
        end += 1

    # 구간 슬라이스
    before = df.iloc[max(0, losing_start - WINDOW): losing_start]
    during = df.iloc[losing_start: end + 1]
    after = df.iloc[end + 1: min(len(df), end + 1 + WINDOW)]

    # 요약 지표
    summary = {
        "losing_start_time": str(df.loc[losing_start, "game_datetime"]),
        "losing_end_time": str(df.loc[end, "game_datetime"]),
        "losing_len": int(len(during)),

        "before_avg_kda": safe_mean(before["kda"]) if len(before) else None,
        "during_avg_kda": safe_mean(during["kda"]),
        "after_avg_kda": safe_mean(after["kda"]) if len(after) else None,

        "before_avg_deaths": safe_mean(before["deaths"]) if len(before) else None,
        "during_avg_deaths": safe_mean(during["deaths"]),
        "after_avg_deaths": safe_mean(after["deaths"]) if len(after) else None,

        "before_avg_kp": safe_mean(before["kill_participation"]) if len(before) else None,
        "during_avg_kp": safe_mean(during["kill_participation"]),
        "after_avg_kp": safe_mean(after["kill_participation"]) if len(after) else None,

        "before_champion_changes": int((before["champion"] != before["champion"].shift(1)).sum()) if len(before) else None,
        "during_champion_changes": int((during["champion"] != during["champion"].shift(1)).sum()),
        "after_champion_changes": int((after["champion"] != after["champion"].shift(1)).sum()) if len(after) else None,

        "during_tilt_score_avg": safe_mean(during["tilt_score"]),
        "during_tilt_flag_rate": safe_mean(during["tilt_flag"])  # 0~1
    }

    summaries.append(summary)

out = pd.DataFrame(summaries)
out.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")

print(f"Saved -> {OUT_PATH}")
print(out.head(10))
