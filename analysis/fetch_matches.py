import os, json, time
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("RIOT_API_KEY")
HEADERS = {"X-Riot-Token": API_KEY}

match_ids = [
    'KR_8031481672', 'KR_8031437558', 'KR_8031390854', 'KR_8031326914',
    'KR_8031287804', 'KR_8031256006', 'KR_8031207300', 'KR_8029993559',
    'KR_8027636339', 'KR_8027580511', 'KR_8027520923', 'KR_8027507061',
    'KR_8027453808', 'KR_8027427260', 'KR_8025958830', 'KR_8025882731',
    'KR_8025824957', 'KR_8025785384', 'KR_8025131189', 'KR_8025097458'
]

os.makedirs("data/raw", exist_ok=True)

def fetch_one(match_id: str):
    url = f"https://asia.api.riotgames.com/lol/match/v5/matches/{match_id}"
    res = requests.get(url, headers=HEADERS)

    if res.status_code == 200:
        path = f"data/raw/{match_id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(res.json(), f, ensure_ascii=False, indent=2)
        print("saved:", match_id)
        return True

    # 레이트리밋(429) 대응: 잠깐 쉬고 재시도 1회
    if res.status_code == 429:
        wait = int(res.headers.get("Retry-After", "5"))
        print(f"rate limited. wait {wait}s...")
        time.sleep(wait)
        res2 = requests.get(url, headers=HEADERS)
        if res2.status_code == 200:
            path = f"data/raw/{match_id}.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(res2.json(), f, ensure_ascii=False, indent=2)
            print("saved after retry:", match_id)
            return True
        print("fail after retry:", match_id, res2.status_code, res2.text[:120])
        return False

    print("fail:", match_id, res.status_code, res.text[:120])
    return False

for mid in match_ids:
    fetch_one(mid)
    time.sleep(1)  # 과호출 방지
