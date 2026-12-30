
import json
from datetime import datetime, timezone
from pathlib import Path

import nar_data
import jra_data


def load_json(filename):
    path = Path(filename)

    if not path.exists():
        return {}

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        print(f"{filename} の読み込みエラー: {error}")
        return {}


def main():
    print("競馬データの更新を開始します")

    # 地方競馬データの読み込み
    nar_data.main()
    nar = load_json("nar_data.json")

    # 中央競馬データの準備
    jra_data.create_jra_data()
    jra = load_json("jra_data.json")

    nar_races = nar.get("races", [])
    jra_races = jra.get("races", [])

    # データを統合
    combined_races = []

    for race in jra_races:
        race["source"] = "JRA"
        combined_races.append(race)

    for race in nar_races:
        race["source"] = "NAR"
        combined_races.append(race)

    result = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "sources": {
            "JRA": "準備中",
            "NAR": "CSVデータ待ち"
        },
        "race_count": len(combined_races),
        "races": combined_races
    }

    Path("data.json").write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("データ統合完了")
    print(f"登録レース数: {len(combined_races)}")


if __name__ == "__main__":
    main()
