import pandas as pd


def patch_to_key(patch: str):
    """
    "26.2" -> (26, 2)
    """
    if not isinstance(patch, str):
        return None
    try:
        major, minor = patch.split(".", 1)
        return (int(major), int(minor))
    except Exception:
        return None


def compare_patch_to_all_before(
    df: pd.DataFrame,
    target_patch: str,
    min_games_before: int = 3,
    min_games_after: int = 3,
) -> pd.DataFrame:
    """
    선택한 패치(target_patch)를 기준으로,
    이전 모든 패치(before)와 비교하여 챔피언별 승률/KDA 변화량을 계산한다.

    필요 컬럼: patch, champion, win, kda
    """
    EXPECTED = [
        "champion",
        "games_before",
        "games_after",
        "win_rate_before",
        "win_rate_after",
        "win_rate_delta",
        "kda_before",
        "kda_after",
        "kda_delta",
    ]

    if df is None or len(df) == 0:
        return pd.DataFrame(columns=EXPECTED)

    need = {"patch", "champion", "win", "kda"}
    if not need.issubset(set(df.columns)):
        return pd.DataFrame(columns=EXPECTED)

    df = df.copy()
    df["patch_key"] = df["patch"].apply(patch_to_key)
    target_key = patch_to_key(target_patch)

    if target_key is None:
        return pd.DataFrame(columns=EXPECTED)

    # 숫자 보정
    df["win"] = pd.to_numeric(df["win"], errors="coerce")
    df["kda"] = pd.to_numeric(df["kda"], errors="coerce")

    before = df[df["patch_key"].apply(lambda x: x is not None and x < target_key)]
    after = df[df["patch_key"] == target_key]

    if len(after) == 0:
        # 해당 패치 데이터가 없으면 비교 불가
        return pd.DataFrame(columns=EXPECTED)

    # 챔피언별 집계
    b = (
        before.groupby("champion")
        .agg(games_before=("win", "size"),
             win_rate_before=("win", "mean"),
             kda_before=("kda", "mean"))
        .reset_index()
    )

    a = (
        after.groupby("champion")
        .agg(games_after=("win", "size"),
             win_rate_after=("win", "mean"),
             kda_after=("kda", "mean"))
        .reset_index()
    )

    out = pd.merge(b, a, on="champion", how="inner")

    # 표본 가드
    out = out[
        (out["games_before"] >= min_games_before) &
        (out["games_after"] >= min_games_after)
    ].copy()

    if len(out) == 0:
        return pd.DataFrame(columns=EXPECTED)

    out["win_rate_delta"] = out["win_rate_after"] - out["win_rate_before"]
    out["kda_delta"] = out["kda_after"] - out["kda_before"]

    # 보기 좋게 라운딩
    for c in ["win_rate_before", "win_rate_after", "win_rate_delta", "kda_before", "kda_after", "kda_delta"]:
        out[c] = out[c].astype(float).round(3)

    out = out.sort_values(["win_rate_delta", "kda_delta"], ascending=False).reset_index(drop=True)
    return out[EXPECTED]


def available_patches(df: pd.DataFrame):
    """
    df에서 사용 가능한 패치 목록을 최신 -> 과거 순으로 반환
    """
    if df is None or len(df) == 0 or "patch" not in df.columns:
        return []
    keys = []
    for p in df["patch"].dropna().unique().tolist():
        k = patch_to_key(p)
        if k is not None:
            keys.append((k, p))
    keys = sorted(keys, key=lambda x: x[0], reverse=True)
    return [p for _, p in keys]
