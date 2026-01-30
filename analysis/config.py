# 최근 몇 판 수집할지
MATCH_COUNT = 50

# 랭크 솔로/듀오, 랭크 자유(자랭)
# (혹시 너 게임이 “솔랭/자랭”이 아닌 큐까지 포함하고 싶으면 여기에 추가)
ALLOWED_QUEUE_IDS = {420, 440}

# 연패 기준
LOSING_STREAK_N = 3
WINDOW = 3  # 연패 전/후 비교 몇 경기 볼지

# 난이도 기준
DIFFICULTY_MIN_GAMES = 20
EARLY_GAMES = 5  # 초반 구간
LATE_GAMES = 5   # 후반 구간(최근 N판)
