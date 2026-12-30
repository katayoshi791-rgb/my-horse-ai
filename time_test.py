import csv
import json
import re
from pathlib import Path
from itertools import combinations

SOURCE = Path("data.json")
OUTPUT = Path("time_test.csv")

FACTORS = [
    ("騎手成績", "騎手成績"),
    ("競馬場成績", "当競馬場成績"),
    ("距離成績", "うち当距離成績"),
    ("左右成績", "左右成績")
]

def get_date(race):
    candidates = [
        race.get("date", ""),
        race.get("race_id", ""),
        race.get("id", "")
    ]

    for value in candidates:
        match = re.search(r"20\d{6}", str(value))
        if match:
            return match.group(0)

    return None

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

def pct(values, key):
    if not values:
        return ""

    return round(
        sum(x[key] for x in values) / len(values) * 100,
        1
    )

def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    # 日付を取得できるレースだけを対象にする
    dated = []

    for race in races:
        date = get_date(race)

        if date:
            dated.append((date, race))

    dates = sorted(set(date for date, race in dated))

    if len(dates) < 2:
        raise ValueError("日付が2日分以上必要です。")

    # 日付単位で前半70%、後半30%に分割
    split_index = int(len(dates) * 0.7)
    split_index = max(1, min(split_index, len(dates) - 1))

    train_dates = set(dates[:split_index])
    test_dates = set(dates[split_index:])

    patterns = []

    for count in range(5):
        for group in combinations(FACTORS, count):
            removed = tuple(item[1] for item in group)
            labels = [item[0] for item in group]

            patterns.append({
                "label": "なし" if not labels else "・".join(labels),
                "removed": removed
            })

    train_results = {
        p["label"]: [] for p in patterns
    }
    test_results = {
        p["label"]: [] for p in patterns
    }

    # 全パターン共通の評価対象レースを作る
    for date, race in dated:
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

        destination = (
            train_results if date in train_dates
            else test_results
        )

        for pattern in patterns:
            result = evaluate(
                horses,
                race,
                pattern["removed"]
            )

            if result is not None:
                destination[pattern["label"]].append(result)

    # 学習期間の◎3着以内率を優先して設定を選ぶ
    # 同率なら◎1着率、その次に4頭3着以内率
    best = max(
        patterns,
        key=lambda p: (
            pct(train_results[p["label"]], "place")
            if train_results[p["label"]] else -1,
            pct(train_results[p["label"]], "win")
            if train_results[p["label"]] else -1,
            pct(train_results[p["label"]], "top4_place")
            if train_results[p["label"]] else -1
        )
    )

    rows = []

    # 学習期間：16パターンを比較
    for pattern in patterns:
        values = train_results[pattern["label"]]

        rows.append({
            "区分": "学習期間",
            "設定": pattern["label"],
            "選択": "最良" if pattern["label"] == best["label"] else "",
            "対象レース数": len(values),
            "◎1着率": pct(values, "win"),
            "◎3着以内率": pct(values, "place"),
            "4頭3着以内率": pct(values, "top4_place"),
            "4頭1着含有率": pct(values, "top4_win")
        })

    # 検証期間：現行設定と学習期間で選んだ設定だけを評価
    validation_patterns = [
        next(p for p in patterns if p["label"] == "なし"),
        best
    ]

    for pattern in validation_patterns:
        values = test_results[pattern["label"]]

        rows.append({
            "区分": "未来検証",
            "設定": pattern["label"],
            "選択": "学習期間で選択" if pattern["label"] == best["label"] else "現行設定",
            "対象レース数": len(values),
            "◎1着率": pct(values, "win"),
            "◎3着以内率": pct(values, "place"),
            "4頭3着以内率": pct(values, "top4_place"),
            "4頭1着含有率": pct(values, "top4_win")
        })

    fields = [
        "区分", "設定", "選択", "対象レース数",
        "◎1着率", "◎3着以内率",
        "4頭3着以内率", "4頭1着含有率"
    ]

    with OUTPUT.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print("日付数:", len(dates))
    print("学習期間:", min(train_dates), "～", max(train_dates))
    print("検証期間:", min(test_dates), "～", max(test_dates))
    print("選択設定:", best["label"])
    print("保存先:", OUTPUT)

if __name__ == "__main__":
    main()
