
import csv
import json
from pathlib import Path

SOURCE = Path("data.json")
OUTPUT = Path("coverage_report.csv")

FIELDS = [
    "race_id", "date", "track",
    "出走馬数", "評価可能頭数", "評価可能率",
    "全成績あり", "競馬場成績あり",
    "距離成績あり", "騎手成績あり",
    "左右成績あり", "全項目あり"
]

def valid_record(value):
    import re
    m = re.fullmatch(r"\s*\d+-\d+-\d+-\d+\s*", str(value or ""))
    if not m:
        return False
    return sum(map(int, str(value).strip().split("-"))) > 0

def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    rows = []
    total_horses = 0
    total_scoreable = 0
    total_full = 0
    total_races = 0
    fully_covered_races = 0

    for race in races:
        info = race.get("race_info", {})
        horses = race.get("horses", [])

        starters = [
            h for h in horses
            if not any(word in (
                str(h.get("着差", "")) +
                str(h.get("状態", "")) +
                str(h.get("出走状態", ""))
            ) for word in ["取消", "除外"])
        ]

        if not starters:
            continue

        counts = {
            "all": 0, "course": 0,
            "distance": 0, "jockey": 0,
            "side": 0, "full": 0
        }

        scoreable = 0

        for h in starters:
            values = {
                "all": valid_record(h.get("全成績")),
                "course": valid_record(h.get("当競馬場成績")),
                "distance": valid_record(h.get("うち当距離成績")),
                "jockey": valid_record(h.get("騎手成績"))
            }

            direction = str(info.get("回り", ""))
            side_value = ""

            if "左" in direction:
                side_value = h.get("ダート左成績", "")
            elif "右" in direction:
                side_value = h.get("ダート右成績", "")

            values["side"] = valid_record(side_value)

            for key in values:
                if values[key]:
                    counts[key] += 1

            if any(values.values()):
                scoreable += 1

            if all(values.values()):
                counts["full"] += 1

        n = len(starters)
        total_horses += n
        total_scoreable += scoreable
        total_full += counts["full"]
        total_races += 1

        if scoreable == n:
            fully_covered_races += 1

        rows.append({
            "race_id": race.get("race_id", ""),
            "date": race.get("date", ""),
            "track": race.get("track", ""),
            "出走馬数": n,
            "評価可能頭数": scoreable,
            "評価可能率": round(scoreable / n * 100, 1),
            "全成績あり": counts["all"],
            "競馬場成績あり": counts["course"],
            "距離成績あり": counts["distance"],
            "騎手成績あり": counts["jockey"],
            "左右成績あり": counts["side"],
            "全項目あり": counts["full"]
        })

    summary = {
        "race_id": "全体集計",
        "date": "",
        "track": "",
        "出走馬数": total_horses,
        "評価可能頭数": total_scoreable,
        "評価可能率": round(
            total_scoreable / total_horses * 100, 1
        ) if total_horses else 0,
        "全成績あり": "",
        "競馬場成績あり": "",
        "距離成績あり": "",
        "騎手成績あり": "",
        "左右成績あり": "",
        "全項目あり": total_full
    }

    rows.append(summary)

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print("対象レース:", total_races)
    print("出走馬数:", total_horses)
    print("評価可能頭数:", total_scoreable)
    print("評価可能率:", summary["評価可能率"], "%")
    print("全馬を評価できたレース:", fully_covered_races)
    print("保存先:", OUTPUT)

if __name__ == "__main__":
    main()
