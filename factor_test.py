
import csv
import json
import re
from pathlib import Path

SOURCE = Path("data.json")
OUTPUT = Path("factor_test.csv")

def parse_record(value):
    m = re.fullmatch(
        r"\s*(\d+)-(\d+)-(\d+)-(\d+)\s*",
        str(value or "")
    )
    if not m:
        return None

    a = list(map(int, m.groups()))
    n = sum(a)

    if n == 0:
        return None

    return {
        "win": a[0] / n,
        "place": sum(a[:3]) / n
    }

def record_score(value):
    r = parse_record(value)
    if r is None:
        return None
    return (r["win"] * 60 + r["place"] * 40) * 100

def excluded(h):
    text = (
        str(h.get("着差", "")) +
        str(h.get("状態", "")) +
        str(h.get("出走状態", ""))
    )
    return "取消" in text or "除外" in text

def finish(h):
    value = str(h.get("着順", "")).strip()
    if not re.fullmatch(r"\d+", value):
        return None
    n = int(value)
    return n if n > 0 else None

def get_score(h, race, removed=None):
    info = race.get("race_info", {})
    direction = str(info.get("回り", ""))

    items = [
        ("全成績", 35),
        ("当競馬場成績", 20),
        ("うち当距離成績", 20),
        ("騎手成績", 15)
    ]

    values = []

    for key, weight in items:
        if key == removed:
            continue
        values.append((record_score(h.get(key)), weight))

    if "左" in direction:
        side_key = "ダート左成績"
    elif "右" in direction:
        side_key = "ダート右成績"
    else:
        side_key = None

    if side_key and removed != "左右成績":
        values.append((record_score(h.get(side_key)), 10))

    total = 0
    weight_total = 0

    for value, weight in values:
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
        s = get_score(h, race, removed)
        result = finish(h)

        if s is None or result is None:
            return None

        ranked.append({
            "score": s,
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
        )
    }

def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    tests = [
        ("騎手成績", "騎手成績"),
        ("競馬場成績", "当競馬場成績"),
        ("距離成績", "うち当距離成績"),
        ("左右成績", "左右成績")
    ]

    rows = []

    for label, removed in tests:
        baseline = []
        changed = []

        for race in races:
            all_horses = race.get("horses", [])

            horses = [
                h for h in all_horses
                if not excluded(h)
            ]

            if not horses:
                continue

            base_result = evaluate(horses, race, None)
            changed_result = evaluate(horses, race, removed)

            if base_result is None or changed_result is None:
                continue

            baseline.append(base_result)
            changed.append(changed_result)

        n = len(baseline)

        def pct(values, key):
            if not values:
                return ""
            return round(
                sum(x[key] for x in values) / len(values) * 100,
                1
            )

        rows.append({
            "比較項目": label,
            "比較対象レース数": n,
            "現行◎1着率": pct(baseline, "win"),
            "項目除外後◎1着率": pct(changed, "win"),
            "現行◎3着以内率": pct(baseline, "place"),
            "項目除外後◎3着以内率": pct(changed, "place"),
            "現行4頭3着以内率": pct(baseline, "top4_place"),
            "項目除外後4頭3着以内率": pct(changed, "top4_place")
        })

    fields = [
        "比較項目",
        "比較対象レース数",
        "現行◎1着率",
        "項目除外後◎1着率",
        "現行◎3着以内率",
        "項目除外後◎3着以内率",
        "現行4頭3着以内率",
        "項目除外後4頭3着以内率"
    ]

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    for row in rows:
        print(row)

    print("保存先:", OUTPUT)

if __name__ == "__main__":
    main()
