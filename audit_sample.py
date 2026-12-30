
import csv
import json
from pathlib import Path
from collections import defaultdict

SOURCE = Path("data.json")
OUTPUT = Path("audit_repeat.csv")


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    # 馬名ごとに全レースの記録を集める
    horses_by_name = defaultdict(list)

    for race in races:
        info = race.get("race_info", {})

        for horse in race.get("horses", []):
            name = str(horse.get("馬名", "")).strip()
            if not name:
                continue

            horses_by_name[name].append({
                "race_id": race.get("race_id", ""),
                "date": race.get("date", ""),
                "track": race.get("track", ""),
                "race_number": race.get("race_number", ""),
                "horse_number": horse.get("馬番", ""),
                "horse_name": name,
                "全成績": horse.get("全成績", ""),
                "当競馬場成績": horse.get("当競馬場成績", ""),
                "うち当距離成績": horse.get("うち当距離成績", ""),
                "騎手成績": horse.get("騎手成績", ""),
                "着順": horse.get("着順", ""),
                "着差": horse.get("着差", ""),
                "人気": horse.get("人気", ""),
                "race_direction": info.get("回り", ""),
                "distance": info.get("距離", "")
            })

    # 複数レースに登場する馬だけ抽出
    repeated = []
    for name, records in horses_by_name.items():
        if len(records) >= 2:
            repeated.extend(records)

    # 馬名・日付順に並べる
    repeated.sort(key=lambda x: (x["horse_name"], x["date"], x["race_id"]))

    fields = [
        "race_id", "date", "track", "race_number",
        "horse_number", "horse_name",
        "全成績", "当競馬場成績", "うち当距離成績",
        "騎手成績", "着順", "着差", "人気",
        "race_direction", "distance"
    ]

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(repeated)

    repeated_names = sum(
        1 for records in horses_by_name.values()
        if len(records) >= 2
    )

    print("全レース数:", len(races))
    print("複数回登場した馬:", repeated_names)
    print("抽出した出走記録:", len(repeated))
    print("保存先:", OUTPUT)

if __name__ == "__main__":
    main()
