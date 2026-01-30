import os
import json
import pandas as pd
from datetime import datetime

# === 설정 ===
PROJECT_ROOT = "/Users/min/Analysis-of-League-of-Legends"
RAW_DIR = os.path.join(PROJECT_ROOT, "data", "raw")
OUT_PATH = os.path.join(PROJECT_ROOT, "data", "processed", "player_match.csv")

# 네 puuid (이미 성공한 값)
MY_PUUID = "nyUMU8WrioUfX6jwCaHrHyIM4nALC2G8CYIrA7lOc52gxG9f06uRQbBz7M20fpnetPtrZGP9wvZpRg"

rows = []

def ms_to_datetime(ms):
    return datetime.fromtimestamp(ms / 1000)

for fname in os.listdir(RAW_DIR):
    if not fname.endswith(".json"):
        continue

    match_id = fname.replace(".json", "")
    fpath = os.path.join(RAW_DIR, fname)

    with open(fpath, "r", encoding="utf-8") as f:
        data = json.load(f)

    info = data.get("info", {})
    participants = info.get("participants", [])

    # 팀 총 킬 계산용: team_id -> total_kills
    team_kills = {}
    for p in participants:
        tid = p.get("teamId")
        team_kills[tid] = team_kills.get(tid, 0) + p.get("kills", 0)

    # 내 플레이어 찾기
    me = None
    for p in participants:
        if p.get("puuid") == MY_PUUID:
            me = p
            break

    if me is None:
        continue  # 혹시 다른 모드/이상 데이터면 스킵

    kills = me.get("kills", 0)
    deaths = me.get("deaths", 0)
    assists = me.get("assists", 0)
    kda = (kills + assists) / max(1, deaths)

    tid = me.get("teamId")
    tk = team_kills.get(tid, 0)
    kp = (kills + assists) / max(1, tk)

    cs = (me.get("totalMinionsKilled", 0) or 0) + (me.get("neutralMinionsKilled", 0) or 0)

    row = {
        "match_id": match_id,
        "game_datetime": ms_to_datetime(info.get("gameCreation", 0)),
        "game_duration": info.get("gameDuration", 0),
        "queue_id": info.get("queueId"),
        "patch": info.get("gameVersion"),
        "champion": me.get("championName"),
        "team_id": tid,
        "team_position": me.get("teamPosition"),
        "win": int(bool(me.get("win"))),
        "kills": kills,
        "deaths": deaths,
        "assists": assists,
        "kda": round(kda, 3),
        "kill_participation": round(kp, 3),
        "total_damage_to_champs": me.get("totalDamageDealtToChampions"),
        "damage_taken": me.get("totalDamageTaken"),
        "gold_earned": me.get("goldEarned"),
        "cs": cs,
        "vision_score": me.get("visionScore"),
        "solo_kills": me.get("soloKills", None),
    }

    rows.append(row)

df = pd.DataFrame(rows)

# 시간순 정렬 (연패/멘탈 분석 필수)
df = df.sort_values("game_datetime").reset_index(drop=True)

# 저장
df.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")

print(f"Saved {len(df)} rows -> {OUT_PATH}")
print(df.head(3))
