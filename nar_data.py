
import csv
import json
from pathlib import Path
from datetime import datetime, timezone

DATA_DIR = Path("nar_data")
OUTPUT_FILE = Path("nar_data.json")


def read_csv_file(path):
    """CSVを文字コードを判定しながら読み込む"""
    for encoding in ("utf-8-sig", "cp932", "utf-8"):
        try:
            with open(path, "r", encoding=encoding, newline="") as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue

    raise ValueError(f"文字コードを判定できません: {path.name}")


def race_key(row):
    """競馬場・日付・レース番号でレースを識別"""
    return (
        row.get("競馬場", "").strip(),
        row.get("競走年月日", "").strip(),
        row.get("レース番号", "").strip()
    )


def main():
    print("地方競馬CSVの読み込みを開始します")

    files = list(DATA_DIR.glob("*.csv"))

    if not files:
        print("CSVファイルが見つかりません")
        return

    horses = {}
    race_infos = {}
    paybacks = {}

    for file in files:
        name = file.stem.lower()

        try:
            rows = read_csv_file(file)
        except Exception as error:
            print(f"読み込み失敗: {file.name}: {error}")
            continue

        print(f"{file.name}: {len(rows)}件")

        if "horselist" in name:
            for row in rows:
                key = race_key(row)
                if not all(key):
                    continue
                horses.setdefault(key, []).append(row)

        elif "racelist" in name:
            for row in rows:
                key = race_key(row)
                if not all(key):
                    continue
                race_infos[key] = row

        elif "payback" in name:
            for row in rows:
                key = race_key(row)
                if not all(key):
                    continue
                paybacks[key] = row

    all_keys = set(horses) | set(race_infos) | set(paybacks)

    races = []

    for key in sorted(all_keys):
        track, date, number = key

        races.append({
            "race_id": f"{date}_{track}_{number}",
            "source": "NAR",
            "track": track,
            "date": date,
            "race_number": number,
            "race_info": race_infos.get(key, {}),
            "horses": horses.get(key, []),
            "payback": paybacks.get(key, {})
        })

    result = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "NAR official CSV",
        "race_count": len(races),
        "horse_count": sum(
            len(race["horses"]) for race in races
        ),
        "races": races
    }

    OUTPUT_FILE.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("読み込み完了！")
    print(f"レース数: {len(races)}")
    print(f"出走馬データ数: {result['horse_count']}")
    print("nar_data.json を保存しました")


if __name__ == "__main__":
    main()
