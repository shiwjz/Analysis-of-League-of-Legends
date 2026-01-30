import os, time, json
import requests
from dotenv import load_dotenv
from urllib.parse import quote

load_dotenv()
API_KEY = os.getenv("RIOT_API_KEY")
if not API_KEY:
    raise ValueError("RIOT_API_KEY가 .env에 없어!")

HEADERS = {"X-Riot-Token": API_KEY}
ASIA = "https://asia.api.riotgames.com"

def get_puuid(game_name: str, tag_line: str) -> str:
    url = f"{ASIA}/riot/account/v1/accounts/by-riot-id/{quote(game_name)}/{quote(tag_line)}"
    r = requests.get(url, headers=HEADERS)
    r.raise_for_status()
    return r.json()["puuid"]

def get_match_ids(puuid: str, count: int = 50, start: int = 0):
    url = f"{ASIA}/lol/match/v5/matches/by-puuid/{puuid}/ids"
    r = requests.get(url, headers=HEADERS, params={"start": start, "count": count})
    r.raise_for_status()
    return r.json()

def fetch_match_detail(match_id: str):
    url = f"{ASIA}/lol/match/v5/matches/{match_id}"
    r = requests.get(url, headers=HEADERS)
    if r.status_code == 429:
        wait = int(r.headers.get("Retry-After", "5"))
        time.sleep(wait)
        r = requests.get(url, headers=HEADERS)
    r.raise_for_status()
    return r.json()

def cache_matches(match_ids, raw_dir: str):
    os.makedirs(raw_dir, exist_ok=True)
    saved = 0
    for mid in match_ids:
        path = os.path.join(raw_dir, f"{mid}.json")
        if os.path.exists(path):
            continue
        data = fetch_match_detail(mid)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        saved += 1
        time.sleep(1)  # 과호출 방지
    return saved
