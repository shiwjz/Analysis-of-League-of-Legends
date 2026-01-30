import pandas as pd
from .config import LOSING_STREAK_N, WINDOW, DIFFICULTY_MIN_GAMES, EARLY_GAMES, LATE_GAMES


def add_tilt_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
    df = df.sort_values("game_datetime").reset_index(drop=True)

    streak_type, streak_len = [], []
    cur_type, cur_len = None, 0

    for w in df["win"].astype(int).tolist():
        t = "W" if w == 1 else "L"
        if t == cur_type:
            cur_len += 1
        else:
            cur_type, cur_len = t, 1
        streak_type.append(cur_type)
        streak_len.append(cur_len)

    df["streak_type"] = streak_type
    df["streak_len"] = streak_len
    df["is_losing_streak"] = (
        (df["streak_type"] == "L") & (df["streak_len"] >= LOSING_STREAK_N)
    ).astype(int)
    return df


def summarize_tilt_windows(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
    df = df.sort_values("game_datetime").reset_index(drop=True)

    # 연패 시작 인덱스(LOSING_STREAK_N 연패가 되는 지점)
    start_idxs = df.index[
        (df["streak_type"] == "L") & (df["streak_len"] == LOSING_STREAK_N)
    ].tolist()

    summaries = []

    def mean_num(s):
        return float(pd.to_numeric(s, errors="coerce").mean())

    for start in start_idxs:
        losing_start = start - (LOSING_STREAK_N - 1)

        end = start
        while end + 1 < len(df) and df.loc[end + 1, "streak_type"] == "L":
            end += 1

        before = df.iloc[max(0, losing_start - WINDOW): losing_start]
        during = df.iloc[losing_start: end + 1]
        after = df.iloc[end + 1: min(len(df), end + 1 + WINDOW)]

        summaries.append({
            "losing_start_time": str(df.loc[losing_start, "game_datetime"]),
            "losing_end_time": str(df.loc[end, "game_datetime"]),
            "losing_len": int(len(during)),
            "before_avg_kda": mean_num(before["kda"]) if len(before) else None,
            "during_avg_kda": mean_num(during["kda"]),
            "after_avg_kda": mean_num(after["kda"]) if len(after) else None,
            "before_avg_deaths": mean_num(before["deaths"]) if len(before) else None,
            "during_avg_deaths": mean_num(during["deaths"]),
            "after_avg_deaths": mean_num(after["deaths"]) if len(after) else None,
            "during_champion_changes": int((during["champion"] != during["champion"].shift(1)).sum()),
        })

    return pd.DataFrame(summaries)


def build_difficulty_index(df: pd.DataFrame) -> pd.DataFrame:
    EXPECTED = [
        "champion", "games",
        "early_win_rate", "late_win_rate", "win_gain",
        "early_kda", "late_kda", "kda_gain",
        "difficulty_score"
    ]

    df = df.copy()
    df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
    df = df.sort_values("game_datetime").reset_index(drop=True)

    # 숫자형 보정(문자 들어와도 평균 계산되게)
    df["win"] = pd.to_numeric(df["win"], errors="coerce")
    df["kda"] = pd.to_numeric(df["kda"], errors="coerce")

    rows = []
    for champ, g in df.groupby("champion"):
        g = g.reset_index(drop=True)
        n = len(g)

        if n < DIFFICULTY_MIN_GAMES:
            continue

        early = g.iloc[:EARLY_GAMES]
        late = g.iloc[-LATE_GAMES:]

        early_win = early["win"].mean()
        late_win = late["win"].mean()
        early_kda = early["kda"].mean()
        late_kda = late["kda"].mean()

        win_gain = late_win - early_win
        kda_gain = late_kda - early_kda

        # 체감 난이도(= 초반 대비 얼마나 좋아졌나)
        difficulty_score = win_gain + (kda_gain * 0.2)

        rows.append({
            "champion": champ,
            "games": int(n),
            "early_win_rate": round(float(early_win), 3) if pd.notna(early_win) else None,
            "late_win_rate": round(float(late_win), 3) if pd.notna(late_win) else None,
            "win_gain": round(float(win_gain), 3) if pd.notna(win_gain) else None,
            "early_kda": round(float(early_kda), 3) if pd.notna(early_kda) else None,
            "late_kda": round(float(late_kda), 3) if pd.notna(late_kda) else None,
            "kda_gain": round(float(kda_gain), 3) if pd.notna(kda_gain) else None,
            "difficulty_score": round(float(difficulty_score), 3) if pd.notna(difficulty_score) else None,
        })

    diff = pd.DataFrame(rows)

    # 결과가 비면(예: 기준 판수 이상 챔피언 없음) 컬럼만 가진 빈 DF 반환
    if diff.empty:
        return pd.DataFrame(columns=EXPECTED)

    # 혹시 컬럼이 일부 빠졌으면 보정
    for c in EXPECTED:
        if c not in diff.columns:
            diff[c] = pd.NA

    diff = diff[EXPECTED].sort_values("difficulty_score", ascending=False).reset_index(drop=True)
    return diff
