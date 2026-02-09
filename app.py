import os
import math
import re
from flask import Flask, request, jsonify, render_template_string
import pandas as pd

from analysis.config import MATCH_COUNT
from analysis.riot_api import get_puuid, get_match_ids, cache_matches
from analysis.build_player_table_for_puuid import build_player_table
from analysis.mvp_analysis import add_tilt_features, summarize_tilt_windows, build_difficulty_index
from analysis.patch_analysis import compare_patch_to_all_before, available_patches
from analysis.utils import patch16_to_patch26, is_season_26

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
    <h3 style="margin-top:24px;">패치 영향 분석</h3>
    <div style="display:flex; gap:8px; align-items:center; margin-bottom:10px;">
    <label>기준 패치:</label>
    <select id="patchSelect"></select>
    </div>
    <div id="patchImpact" style="padding:12px;border:1px solid #eee;border-radius:10px;">-</div>

  <h3 style="margin-top:24px;">멘탈(연패) 요약</h3>
  <div id="tilt" style="padding:12px;border:1px solid #eee;border-radius:10px;">-</div>

  <h3 style="margin-top:24px;">난이도 TOP (20판 이상 챔피언)</h3>
  <div id="diff"></div>

  <script>
  // ✅ patchSelect 바뀌면 재분석 (riotId가 있을 때만)
  document.addEventListener("DOMContentLoaded", () => {
    const sel = document.getElementById("patchSelect");
    if (sel) {
      sel.addEventListener("change", () => {
        const riotId = document.getElementById("riotId").value.trim();
        if (riotId.includes("#")) run();
      });
    }
  });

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
    const targetPatch = document.getElementById("patchSelect")?.value || "";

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
        body: JSON.stringify({ riotId, targetPatch })
      });

      const data = await res.json();

      if (!res.ok || data.ok === false) {
        status.textContent = `실패: ${data.error || ("HTTP " + res.status)}`;
        return;
      }

      status.textContent = `완료! 랭크 경기(솔랭/자랭) ${data.ranked_matches_after_filter}판 분석`;

      // ✅ 멘탈
      const tiltRows = data.tilt_summary_preview || [];
      tilt.innerHTML = tiltRows.length ? renderTable(tiltRows) : "연패 구간이 없거나 표본이 부족해!";

      // ✅ 난이도
      const diffRows = data.difficulty_preview_top || [];
      diff.innerHTML = diffRows.length ? renderTable(diffRows) : "20판 이상 플레이한 챔피언이 아직 없어!";

      // ✅ 패치 드롭다운
      const sel = document.getElementById("patchSelect");
      const patches = data.available_patches || [];
      if (sel && patches.length) {
        const cur = data.target_patch || patches[0];
        sel.innerHTML = patches.map(p => `<option value="${p}" ${p===cur ? "selected" : ""}>${p}</option>`).join("");
      }

      // ✅ 패치 영향 표 (26시즌이면 표, 아니면 안내문)
      const patchRows = data.patch_meta_preview || [];
      const patchImpact = document.getElementById("patchImpact");
      if (patchImpact) {
        if (data.show_meta_impact === false) {
          patchImpact.textContent = "26시즌 이전 패치에서는 메타 영향 분석을 제공하지 않습니다.";
        } else {
          patchImpact.innerHTML = patchRows.length
            ? renderTable(patchRows)
            : "선택한 패치와 비교할 이전 데이터가 부족해!";
        }
      }

    } catch (e) {
      status.textContent = "요청 실패: " + e;
      console.error(e);
    }
  }

  // ✅ 버튼 onclick="run()"이 확실히 찾도록 전역 등록
  window.run = run;
</script>

</body>
</html>
""")

@app.post("/api/analyze")
def analyze():
   
    try:
        data = request.get_json(force=True) or {}
        riot_id = (data.get("riotId") or "").strip()
        target_patch = (data.get("targetPatch") or "").strip()  # 프론트에서 선택한 패치

        if "#" not in riot_id:
            return jsonify(clean_nan({"ok": False, "error": "riotId는 'gameName#tagLine' 형태여야 해"})), 200

        game_name, tag_line = [x.strip() for x in riot_id.split("#", 1)]

        # 1) puuid
        try:
            puuid = get_puuid(game_name, tag_line)
        except Exception as e:
            return jsonify(clean_nan({"ok": False, "error": f"get_puuid 실패: {type(e).__name__}: {e}"})), 200

        if not puuid:
            return jsonify(clean_nan({"ok": False, "error": "puuid 조회 실패(riot id/region 확인)"})), 200

        # 2) match ids
        try:
            match_ids = get_match_ids(puuid, count=MATCH_COUNT)
        except Exception as e:
            return jsonify(clean_nan({"ok": False, "error": f"get_match_ids 실패: {type(e).__name__}: {e}"})), 200

        if not match_ids:
            return jsonify(clean_nan({"ok": False, "error": "match id 조회 실패(키/레이트리밋/region 문제 가능)"})), 200

        # 3) dirs
        safe_user = re.sub(r"[^a-zA-Z0-9._-]+", "_", f"{game_name}_{tag_line}").strip("_")
        raw_dir = os.path.join("data", "raw", safe_user)
        processed_dir = os.path.join("data", "processed", safe_user)
        os.makedirs(raw_dir, exist_ok=True)
        os.makedirs(processed_dir, exist_ok=True)

        # 4) cache matches
        try:
            newly_saved = cache_matches(match_ids, raw_dir)
        except Exception as e:
            return jsonify(clean_nan({"ok": False, "error": f"cache_matches 실패: {type(e).__name__}: {e}"})), 200

        # 5) build table
        player_csv = os.path.join(processed_dir, "player_match.csv")
        try:
            df = build_player_table(raw_dir, player_csv, puuid)
        except Exception as e:
            return jsonify(clean_nan({
                "ok": False,
                "error": f"build_player_table 실패: {type(e).__name__}: {e}",
                "raw_dir": raw_dir,
                "player_csv": player_csv
            })), 200

        if df is None or len(df) == 0:
            return jsonify(clean_nan({
                "ok": False,
                "riotId": riot_id,
                "puuid": puuid,
                "matches_requested": len(match_ids),
                "matches_newly_saved": newly_saved,
                "ranked_matches_after_filter": 0,
                "error": "player table이 비었어(수집된 match가 없거나 파싱 실패)",
                "patch_description": patch_description,

            })), 200
        

        # 6) ✅ 랭크(솔/자)만 필터
        RANKED_QUEUE_IDS = {420, 440}
        if "queue_id" in df.columns:
            df = df[df["queue_id"].isin(RANKED_QUEUE_IDS)].reset_index(drop=True)

        if len(df) == 0:
            return jsonify(clean_nan({
                "ok": False,
                "riotId": riot_id,
                "puuid": puuid,
                "matches_requested": len(match_ids),
                "matches_newly_saved": newly_saved,
                "ranked_matches_after_filter": 0,
                "error": "최근 50판 중 솔랭/자랭(420/440) 경기가 없어!"
            })), 200
        patches = available_patches(df)

        # ✅ 프론트가 선택한 패치가 없으면 가장 최신(첫 번째) 사용
        if not target_patch:
            target_patch = patches[0] if patches else None

        target_patch_raw = target_patch              # 내부용: '16.2'
        is_26 = is_season_26(target_patch_raw) if target_patch_raw else False

        # ✅ 표시용 문구/표시용 patch (26.x)
        display_patch = patch16_to_patch26(target_patch_raw) if target_patch_raw else None
        if display_patch and is_26:
            patch_description = f"{display_patch} 패치 이후 챔피언 성능 변화 분석"
        elif display_patch:
            patch_description = f"{display_patch} 패치 이후 챔피언 변화 요약 (메타 영향 분석 제외)"
        else:
            patch_description = "패치 정보가 없어 분석할 수 없습니다."


        # 7) tilt + difficulty
        df_tilt = add_tilt_features(df)
        tilt_summary = summarize_tilt_windows(df_tilt)
        diff = build_difficulty_index(df)

        tilt_summary_path = os.path.join(processed_dir, "tilt_summary.csv")
        diff_path = os.path.join(processed_dir, "difficulty_index.csv")

        tilt_summary.to_csv(tilt_summary_path, index=False, encoding="utf-8-sig")
        diff.to_csv(diff_path, index=False, encoding="utf-8-sig")

        tilt_preview = (
            tilt_summary.head(5)
            .where(pd.notnull(tilt_summary.head(5)), None)
            .to_dict(orient="records")
        ) if tilt_summary is not None and len(tilt_summary) else []

        diff_preview = (
            diff.head(10)
            .where(pd.notnull(diff.head(10)), None)
            .to_dict(orient="records")
        ) if diff is not None and len(diff) else []
        # ✅ 26시즌일 때만 "메타 영향" 분석 실행
        if is_26 and target_patch_raw:
            patch_meta = compare_patch_to_all_before(
                df,
                target_patch_raw,
                min_games_before=3,
                min_games_after=3
            )
        else:
            patch_meta = None

        patch_meta_preview = (
            patch_meta.head(10)
            .where(pd.notnull(patch_meta.head(10)), None)
            .to_dict(orient="records")
        ) if patch_meta is not None and len(patch_meta) else []

        # 8) resp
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
            "available_patches": patches,
            "target_patch": target_patch,
            "patch_description": patch_description,
            "show_meta_impact": is_26,
            "patch_meta_preview": patch_meta_preview,
            "patch_description": patch_description,
             "display_patches": [patch16_to_patch26(p) for p in patches],
            "target_patch": patch16_to_patch26(target_patch_raw),

            
        }
        return jsonify(clean_nan(resp)), 200
    

    except Exception as e:
        resp = {"ok": False, "error": f"server error: {type(e).__name__}: {e}"}
        return jsonify(clean_nan(resp)), 200

if __name__ == "__main__":
    app.run(debug=True)
