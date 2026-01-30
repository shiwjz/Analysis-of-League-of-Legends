import os
import pandas as pd

PROJECT_ROOT = "/Users/min/Analysis-of-League-of-Legends"
IN_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "player_match.csv")
OUT_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "player_match_with_tilt.csv")

# 기준값(원하면 나중에 바꾸기)
LOSING_STREAK_N = 3  # 몇 연패부터 "연패 구간"으로 볼지
TILT_SCORE_THRESHOLD = 2.0  # tilt_score가 이 이상이면 tilt_flag=1

df = pd.read_csv(IN_PATH)

# game_datetime이 문자열로 들어왔을 수 있어서 파싱
df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
df = df.sort_values("game_datetime").reset_index(drop=True)

# --- 연승/연패 길이 계산 ---
streak_type = []
streak_len = []

cur_type = None
cur_len = 0

for w in df["win"].astype(int).tolist():
    t = "W" if w == 1 else "L"
    if t == cur_type:
        cur_len += 1
    else:
        cur_type = t
        cur_len = 1
    streak_type.append(cur_type)
    streak_len.append(cur_len)

df["streak_type"] = streak_type
df["streak_len"] = streak_len
df["is_losing_streak"] = ((df["streak_type"] == "L") & (df["streak_len"] >= LOSING_STREAK_N)).astype(int)

# --- tilt_score 계산 (가벼운 버전) ---
# 컨셉:
# 1) 연패가 길수록 +점수
# 2) 직전 경기 대비 deaths 증가하면 +점수
# 3) 직전 경기 대비 kda 하락하면 +점수
# 4) 연패 중 챔피언을 바꾸면(실험픽) +점수

df["prev_deaths"] = df["deaths"].shift(1)
df["prev_kda"] = df["kda"].shift(1)
df["prev_champion"] = df["champion"].shift(1)

df["deaths_up"] = (df["deaths"] > df["prev_deaths"]).astype(int)
df["kda_down"] = (df["kda"] < df["prev_kda"]).astype(int)
df["champion_changed"] = (df["champion"] != df["prev_champion"]).astype(int)

# 연패 구간에서만 tilt_score를 주고, 연패 아니면 0
df["tilt_score"] = 0.0

losing_mask = df["is_losing_streak"] == 1
df.loc[losing_mask, "tilt_score"] = (
    0.5 * df.loc[losing_mask, "streak_len"] +        # 연패 길이 가중
    0.8 * df.loc[losing_mask, "deaths_up"] +         # 데스 증가
    0.8 * df.loc[losing_mask, "kda_down"] +          # KDA 하락
    0.4 * df.loc[losing_mask, "champion_changed"]    # 픽 변경
).round(2)

df["tilt_flag"] = (df["tilt_score"] >= TILT_SCORE_THRESHOLD).astype(int)

# 정리: 디버그 컬럼 일부는 남겨도 좋고, 숨겨도 됨
# 포폴용이면 남겨두는 게 오히려 "설명"이 쉬움
df.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")

print(f"Saved -> {OUT_PATH}")
print(df[[
    "game_datetime","win","streak_type","streak_len",
    "is_losing_streak","deaths","kda","champion",
    "deaths_up","kda_down","champion_changed",
    "tilt_score","tilt_flag"
]].tail(10))

