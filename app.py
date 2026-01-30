import os
import math
from flask import Flask, request, jsonify, render_template_string
import pandas as pd

from analysis.config import MATCH_COUNT
from analysis.riot_api import get_puuid, get_match_ids, cache_matches
from analysis.build_player_table_for_puuid import build_player_table
from analysis.mvp_analysis import add_tilt_features, summarize_tilt_windows, build_difficulty_index

def clean_nan(obj):
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: clean_nan(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean_nan(v) for v in obj]
    return obj

app = Flask(__name__)

@app.get("/")
def home():
    return render_template_string("""
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>LoL Analyzer MVP</title>
  <style>
    body { font-family: -apple-system, system-ui, sans-serif; margin: 40px; }
    input { padding: 10px; width: 320px; }
    button { padding: 10px 14px; margin-left: 8px; }
  </style>
</head>
<body>
  <h1>LoL Analyzer (MVP)</h1>
  <p>Riot ID를 입력하세요: <code>gameName#tagLine</code></p>

  <input id="riotId" placeholder="안녕하세요#나 미" />
  <button onclick="run()">Analyze</button>

  <h3>Result</h3>
  <div id="status" style="padding:12px;background:#f6f8fa;border-radius:10px;">대기중...</div>

  <h3 style="margin-top:24px;">멘탈(연패) 요약</h3>
  <div id="tilt" style="padding:12px;border:1px solid #eee;border-radius:10px;">-</div>

  <h3 style="margin-top:24px;">난이도 TOP (20판 이상 챔피언)</h3>
  <div id="diff"></div>

  <script>
  function renderTable(rows) {
    if (!rows || rows.length === 0) return "<div>데이터 없음</div>";
    const cols = Object.keys(rows[0]);
    const th = cols.map(c => `<th style="text-align:left;padding:8px;border-bottom:1px solid #eee;">${c}</th>`).join("");
    const trs = rows.map(r => {
      const tds = cols.map(c => `<td style="padding:8px;border-bottom:1px solid #f2f2f2;">${r[c] ?? ""}</td>`).join("");
      return `<tr>${tds}</tr>`;
    }).join("");
    return `<table style="border-collapse:collapse;width:100%"><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table>`;
  }

  async function run() {
    const riotId = document.getElementById("riotId").value.trim();
    const status = document.getElementById("status");
    const tilt = document.getElementById("tilt");
    const diff = document.getElementById("diff");

    if (!riotId.includes("#")) {
      status.textContent = "riotId는 gameName#tagLine 형태여야 해!";
      return;
    }

    status.textContent = "분석 중...(처음 조회는 50판 수집 때문에 조금 걸릴 수 있음)";
    tilt.textContent = "-";
    diff.innerHTML = "";

    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ riotId })
      });

      const data = await res.json();

      if (!res.ok || data.ok === false) {
        status.textContent = `실패: ${data.error || ("HTTP " + res.status)}`;
        return;
      }

      status.textContent = `완료! 랭크 경기(솔랭/자랭) ${data.ranked_matches_after_filter}판 분석`;

      const tiltRows = data.tilt_summary_preview || [];
      tilt.innerHTML = tiltRows.length ? renderTable(tiltRows) : "연패 구간이 없거나 표본이 부족해!";

      const diffRows = data.difficulty_preview_top || [];
      diff.innerHTML = diffRows.length ? renderTable(diffRows) : "20판 이상 플레이한 챔피언이 아직 없어!";

    } catch (e) {
      status.textContent = "요청 실패: " + e;
    }
  }
  </script>
</body>
</html>
""")

@app.post("/api/analyze")
def analyze():
    data = request.get_json(force=True)
    riot_id = data.get("riotId", "").strip()

    if "#" not in riot_id:
        return jsonify({"ok": False, "error": "riotId는 'gameName#tagLine' 형태여야 해"}), 400

    game_name, tag_line = [x.strip() for x in riot_id.split("#", 1)]

    # 1) puuid
    puuid = get_puuid(game_name, tag_line)
    if not puuid:
        resp = {"ok": False, "error": "puuid 조회 실패(riot id 확인/region 확인)"}
        return jsonify(clean_nan(resp)), 200

    # 2) match ids
    match_ids = get_match_ids(puuid, count=MATCH_COUNT)
    if not match_ids:
        resp = {"ok": False, "error": "match id 조회 실패(키/레이트리밋/region 문제 가능)"}
        return jsonify(clean_nan(resp)), 200

    # 3) dirs
    safe_user = f"{game_name}_{tag_line}".replace("/", "_")
    raw_dir = os.path.join("data", "raw", safe_user)
    processed_dir = os.path.join("data", "processed", safe_user)
    os.makedirs(processed_dir, exist_ok=True)

    # 4) cache matches
    newly_saved = cache_matches(match_ids, raw_dir)

    # 5) build table (✅ 여기서 에러가 많이 나니까 try로 감싸야 함)
    player_csv = os.path.join(processed_dir, "player_match.csv")
    try:
        df = build_player_table(raw_dir, player_csv, puuid)
    except Exception as e:
        resp = {
            "ok": False,
            "error": f"build_player_table 실패: {type(e).__name__}: {e}",
            "raw_dir": raw_dir,
            "player_csv": player_csv
        }
        return jsonify(clean_nan(resp)), 200

    # 6) ranked filter result
    if len(df) == 0:
        resp = {
            "ok": False,
            "riotId": riot_id,
            "puuid": puuid,
            "matches_requested": len(match_ids),
            "matches_newly_saved": newly_saved,
            "ranked_matches_after_filter": 0,
            "error": "최근 50판 중 솔랭/자랭(큐 필터) 경기가 없어!",
        }
        return jsonify(clean_nan(resp)), 200

    # 7) tilt + difficulty
    df_tilt = add_tilt_features(df)
    tilt_summary = summarize_tilt_windows(df_tilt)
    tilt_summary_path = os.path.join(processed_dir, "tilt_summary.csv")
    tilt_summary.to_csv(tilt_summary_path, index=False, encoding="utf-8-sig")

    diff = build_difficulty_index(df)
    if tilt_summary is None or len(tilt_summary) == 0:
        tilt_preview = []
    else:
        tilt_preview = (
            tilt_summary.head(5)
            .where(pd.notnull(tilt_summary.head(5)), None)
            .to_dict(orient="records")
        )


    diff_path = os.path.join(processed_dir, "difficulty_index.csv")
    diff.to_csv(diff_path, index=False, encoding="utf-8-sig")

    tilt_preview = (
        tilt_summary.head(5)
        .where(pd.notnull(tilt_summary.head(5)), None)
        .to_dict(orient="records")
    )
    diff_preview = (
        diff.head(10)
        .where(pd.notnull(diff.head(10)), None)
        .to_dict(orient="records")
    )

    # 8) ✅ 마지막 응답 (이게 없어서 지금 문제난 거!)
    resp = {
        "ok": True,
        "riotId": riot_id,
        "puuid": puuid,
        "matches_requested": len(match_ids),
        "matches_newly_saved": newly_saved,
        "ranked_matches_after_filter": int(len(df)),
        "outputs": {
            "player_match_csv": player_csv,
            "tilt_summary_csv": tilt_summary_path,
            "difficulty_index_csv": diff_path,
        },
        "tilt_summary_preview": tilt_preview,
        "difficulty_preview_top": diff_preview,
    }
    return jsonify(clean_nan(resp)), 200


if __name__ == "__main__":
    app.run(debug=True)
