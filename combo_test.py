import csv
import json
import re
from pathlib import Path
from itertools import combinations

SOURCE = Path("data.json")
OUTPUT = Path("combo_test.csv")

FACTORS = [
    ("騎手成績", "騎手成績"),
    ("競馬場成績", "当競馬場成績"),
    ("距離成績", "うち当距離成績"),
    ("左右成績", "左右成績")
]

def parse_record(value):
    m = re.fullmatch(
        r"\s*(\d+)-(\d+)-(\d+)-(\d+)\s*",
        str(value or "")
    )
    if not m:
        return None

    a = list(map(int, m.groups()))
    total = sum(a)

    if total == 0:
        return None

    win = a[0] / total
    place = sum(a[:3]) / total

    return (win * 60 + place * 40) * 100

def excluded(h):
    value = (
        str(h.get("着差", "")) +
        str(h.get("状態", "")) +
        str(h.get("出走状態", ""))
    )
    return "取消" in value or "除外" in value

def finish(h):
    value = str(h.get("着順", "")).strip()

    if not re.fullmatch(r"\d+", value):
        return None

    result = int(value)
    return result if result > 0 else None

def get_score(h, race, removed):
    info = race.get("race_info", {})
    direction = str(info.get("回り", ""))

    items = [
        ("全成績", 35),
        ("当競馬場成績", 20),
        ("うち当距離成績", 20),
        ("騎手成績", 15)
    ]

    if "左右成績" not in removed:
        if "左" in direction:
            items.append(("ダート左成績", 10))
        elif "右" in direction:
            items.append(("ダート右成績", 10))

    total = 0
    weight_total = 0

    for key, weight in items:
        if key in removed:
            continue

        value = parse_record(h.get(key))

        if value is None:
            continue

        total += value * weight
        weight_total += weight

    if weight_total == 0:
        return None

    return total / weight_total

def evaluate(horses, race, removed):
    ranked = []

    for h in horses:
        score = get_score(h, race, removed)
        result = finish(h)

        if score is None or result is None:
            return None

        ranked.append({
            "score": score,
            "finish": result
        })

    ranked.sort(key=lambda x: x["score"], reverse=True)

    if not ranked:
        return None

    top = ranked[0]
    top4 = ranked[:4]

    return {
        "win": int(top["finish"] == 1),
        "place": int(top["finish"] <= 3),
        "top4_place": int(
            any(x["finish"] <= 3 for x in top4)
        ),
        "top4_win": int(
            any(x["finish"] == 1 for x in top4)
        )
    }

def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    # 4項目の除外パターンを全16通り作成
    patterns = []

    for count in range(5):
        for group in combinations(FACTORS, count):
            removed = tuple(item[1] for item in group)
            labels = [item[0] for item in group]

            patterns.append({
                "label": "なし" if not labels else "・".join(labels),
                "removed": removed
            })

    results = {p["label"]: [] for p in patterns}

    # 全パターン共通で評価できるレースだけを使用
    for race in races:
        horses = [
            h for h in race.get("horses", [])
            if not excluded(h)
        ]

        if not horses:
            continue

        # 全馬の全成績と着順が必要
        if any(
            parse_record(h.get("全成績")) is None
            or finish(h) is None
            for h in horses
        ):
            continue

        for pattern in patterns:
            result = evaluate(
                horses,
                race,
                pattern["removed"]
            )

            if result is not None:
                results[pattern["label"]].append(result)

    rows = []

    def pct(values, key):
        if not values:
            return ""

        return round(
            sum(x[key] for x in values) / len(values) * 100,
            1
        )

    for pattern in patterns:
        values = results[pattern["label"]]

        rows.append({
            "除外項目": pattern["label"],
            "比較対象レース数": len(values),
            "◎1着率": pct(values, "win"),
            "◎3着以内率": pct(values, "place"),
            "4頭3着以内率": pct(values, "top4_place"),
            "4頭1着含有率": pct(values, "top4_win")
        })

    fields = [
        "除外項目",
        "比較対象レース数",
        "◎1着率",
        "◎3着以内率",
        "4頭3着以内率",
        "4頭1着含有率"
    ]

    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    for row in rows:
        print(row)

    print("保存先:", OUTPUT)

if __name__ == "__main__":
    main()
