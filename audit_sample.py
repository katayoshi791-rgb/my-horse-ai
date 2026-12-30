
import csv
import json
import random
from pathlib import Path

SOURCE = Path("data.json")
OUTPUT = Path("audit_sample.csv")

def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    races = data.get("races", [])

    # 出走馬と着順が確認できるレースだけを候補にする
    candidates = []
    for race in races:
        horses = race.get("horses", [])
        valid = [
            h for h in horses
            if str(h.get("着順", "")).strip().isdigit()
        ]
        if len(valid) >= 3:
            candidates.append((race, valid))

    random.seed(42)
    sample = random.sample(candidates, min(100, len(candidates)))

    fields = [
        "race_id", "track", "date", "race_number",
        "horse_number", "horse_name",
        "全成績", "当競馬場成績", "うち当距離成績",
        "騎手成績", "ダート左成績", "ダート右成績",
        "着順", "着差", "人気", "馬体重", "馬体重増減",
        "race_direction", "distance"
    ]

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()

        for race, horses in sample:
            info = race.get("race_info", {})
            for h in horses:
                writer.writerow({
                    "race_id": race.get("race_id", ""),
                    "track": race.get("track", ""),
                    "date": race.get("date", ""),
                    "race_number": race.get("race_number", ""),
                    "horse_number": h.get("馬番", ""),
                    "horse_name": h.get("馬名", ""),
                    "全成績": h.get("全成績", ""),
                    "当競馬場成績": h.get("当競馬場成績", ""),
                    "うち当距離成績": h.get("うち当距離成績", ""),
                    "騎手成績": h.get("騎手成績", ""),
                    "ダート左成績": h.get("ダート左成績", ""),
                    "ダート右成績": h.get("ダート右成績", ""),
                    "着順": h.get("着順", ""),
                    "着差": h.get("着差", ""),
                    "人気": h.get("人気", ""),
                    "馬体重": h.get("馬体重", ""),
                    "馬体重増減": h.get("馬体重増減", ""),
                    "race_direction": info.get("回り", ""),
                    "distance": info.get("距離", "")
                })

    print(f"抽出レース数: {len(sample)}")
    print(f"保存先: {OUTPUT}")

if __name__ == "__main__":
    main()
