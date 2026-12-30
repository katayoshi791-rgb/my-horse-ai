
import csv
import json
import re
from pathlib import Path

SOURCE = Path("data.json")
OUTPUT = Path("coverage_report.csv")

FIELDS = [
    "race_id", "date", "track",
    "出走馬数", "評価可能頭数", "評価可能率",
    "全成績あり", "全成績保有率",
    "競馬場成績あり", "競馬場成績保有率",
    "距離成績あり", "距離成績保有率",
    "騎手成績あり", "騎手成績保有率",
    "左右成績対象頭数", "左右成績あり", "左右成績保有率",
    "全項目あり", "全項目保有率"
]

def valid_record(value):
    m = re.fullmatch(
        r"\s*(\d+)-(\d+)-(\d+)-(\d+)\s*",
        str(value or "")
    )
    if not m:
        return False
    return sum(map(int, m.groups())) > 0

def rate(count, total):
    return round(count / total * 100, 1) if total else 0

def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    rows = []

    totals = {
        "horses": 0,
        "scoreable": 0,
        "all": 0,
        "course": 0,
        "distance": 0,
        "jockey": 0,
        "side_target": 0,
        "side": 0,
        "full": 0
    }

    fully_covered_races = 0
    total_races = 0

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

        direction = str(info.get("回り", ""))

        counts = {
            "all": 0,
            "course": 0,
            "distance": 0,
            "jockey": 0,
            "side": 0,
            "full": 0
        }

        side_target = 0
        scoreable = 0

        for h in starters:
            values = {
                "all": valid_record(h.get("全成績")),
                "course": valid_record(h.get("当競馬場成績")),
                "distance": valid_record(h.get("うち当距離成績")),
                "jockey": valid_record(h.get("騎手成績"))
            }

            side_applicable = "左" in direction or "右" in direction
            side_value = ""

            if "左" in direction:
                side_value = h.get("ダート左成績", "")
            elif "右" in direction:
                side_value = h.get("ダート右成績", "")

            side_valid = (
                valid_record(side_value)
                if side_applicable else None
            )

            for key, value in values.items():
                if value:
                    counts[key] += 1

            if side_applicable:
                side_target += 1
                if side_valid:
                    counts["side"] += 1

            required = list(values.values())

            if side_applicable:
                required.append(side_valid)

            if any(values.values()) or (
                side_applicable and side_valid
            ):
                scoreable += 1

            if all(required):
                counts["full"] += 1

        n = len(starters)

        totals["horses"] += n
        totals["scoreable"] += scoreable
        totals["all"] += counts["all"]
        totals["course"] += counts["course"]
        totals["distance"] += counts["distance"]
        totals["jockey"] += counts["jockey"]
        totals["side_target"] += side_target
        totals["side"] += counts["side"]
        totals["full"] += counts["full"]

        total_races += 1

        if scoreable == n:
            fully_covered_races += 1

        rows.append({
            "race_id": race.get("race_id", ""),
            "date": race.get("date", ""),
            "track": race.get("track", ""),
            "出走馬数": n,
            "評価可能頭数": scoreable,
            "評価可能率": rate(scoreable, n),
            "全成績あり": counts["all"],
            "全成績保有率": rate(counts["all"], n),
            "競馬場成績あり": counts["course"],
            "競馬場成績保有率": rate(counts["course"], n),
            "距離成績あり": counts["distance"],
            "距離成績保有率": rate(counts["distance"], n),
            "騎手成績あり": counts["jockey"],
            "騎手成績保有率": rate(counts["jockey"], n),
            "左右成績対象頭数": side_target,
            "左右成績あり": counts["side"],
            "左右成績保有率": rate(counts["side"], side_target),
            "全項目あり": counts["full"],
            "全項目保有率": rate(counts["full"], n)
        })

    n = totals["horses"]

    summary = {
        "race_id": "全体集計",
        "date": "",
        "track": "",
        "出走馬数": n,
        "評価可能頭数": totals["scoreable"],
        "評価可能率": rate(totals["scoreable"], n),
        "全成績あり": totals["all"],
        "全成績保有率": rate(totals["all"], n),
        "競馬場成績あり": totals["course"],
        "競馬場成績保有率": rate(totals["course"], n),
        "距離成績あり": totals["distance"],
        "距離成績保有率": rate(totals["distance"], n),
        "騎手成績あり": totals["jockey"],
        "騎手成績保有率": rate(totals["jockey"], n),
        "左右成績対象頭数": totals["side_target"],
        "左右成績あり": totals["side"],
        "左右成績保有率": rate(
            totals["side"], totals["side_target"]
        ),
        "全項目あり": totals["full"],
        "全項目保有率": rate(totals["full"], n)
    }

    rows.append(summary)

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print("対象レース:", total_races)
    print("出走馬数:", n)
    print("評価可能頭数:", totals["scoreable"])
    print("評価可能率:", summary["評価可能率"], "%")
    print("全馬を評価できたレース:", fully_covered_races)
    print("保存先:", OUTPUT)

if __name__ == "__main__":
    main()
