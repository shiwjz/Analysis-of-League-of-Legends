import os, json
import pandas as pd
from datetime import datetime
from .config import ALLOWED_QUEUE_IDS


def ms_to_datetime(ms):
    return datetime.fromtimestamp(ms / 1000)

def parse_patch(game_version: str):
    """
    "26.2.552.1234" -> "26.2"
    """
    if not isinstance(game_version, str):
        return None
    parts = game_version.split(".")
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}"
    return None


def build_player_table(raw_dir: str, out_csv: str, puuid: str):
    rows = []

    for fname in os.listdir(raw_dir):
        if not fname.endswith(".json"):
            continue

        match_id = fname.replace(".json", "")
        with open(os.path.join(raw_dir, fname), "r", encoding="utf-8") as f:
            data = json.load(f)

        info = data.get("info", {})
        queue_id = info.get("queueId")

        # ✅ 솔랭/자랭만 남김 (칼바람 등 제외)
        if queue_id not in ALLOWED_QUEUE_IDS:
            continue

        participants = info.get("participants", [])
        team_kills = {}
        for p in participants:
            tid = p.get("teamId")
            team_kills[tid] = team_kills.get(tid, 0) + p.get("kills", 0)

        me = next((p for p in participants if p.get("puuid") == puuid), None)
        if me is None:
            continue

        kills, deaths, assists = me.get("kills", 0), me.get("deaths", 0), me.get("assists", 0)
        kda = (kills + assists) / max(1, deaths)

        tid = me.get("teamId")
        kp = (kills + assists) / max(1, team_kills.get(tid, 0))

        cs = (me.get("totalMinionsKilled", 0) or 0) + (me.get("neutralMinionsKilled", 0) or 0)

        rows.append({
            "match_id": match_id,
            "game_datetime": ms_to_datetime(info.get("gameCreation", 0)),
            "queue_id": queue_id,
            "patch": info.get("gameVersion"),
            "puuid": puuid,
            "champion": me.get("championName"),
            "team_position": me.get("teamPosition"),
            "win": int(bool(me.get("win"))),
            "kills": kills,
            "deaths": deaths,
            "assists": assists,
            "kda": round(kda, 3),
            "kill_participation": round(kp, 3),
            "solo_kills": me.get("soloKills", None),
            "patch": parse_patch(info.get("gameVersion")),

        })

    df = pd.DataFrame(rows)
    if len(df) == 0:
        os.makedirs(os.path.dirname(out_csv), exist_ok=True)
        df.to_csv(out_csv, index=False, encoding="utf-8-sig")
        return df

    df["game_datetime"] = pd.to_datetime(df["game_datetime"], errors="coerce")
    df = df.sort_values("game_datetime").reset_index(drop=True)
    os.makedirs(os.path.dirname(out_csv), exist_ok=True)
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    return df
