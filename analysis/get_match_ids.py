import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("RIOT_API_KEY")

print("API_KEY loaded?", bool(API_KEY))
if API_KEY:
    print("API_KEY prefix:", API_KEY[:6])  # RGAPI- 가 맞는지 확인용

HEADERS = {"X-Riot-Token": API_KEY or ""}

puuid = "nyUMU8WrioUfX6jwCaHrHyIM4nALC2G8CYIrA7lOc52gxG9f06uRQbBz7M20fpnetPtrZGP9wvZpRg"

url = f"https://asia.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids"

params = {
    "start": 0,
    "count": 20  # 처음엔 20개만
}

res = requests.get(url, headers=HEADERS, params=params)

print("STATUS:", res.status_code)
print("MATCH IDS:", res.json())
