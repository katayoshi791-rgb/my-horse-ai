
import csv
import io
import json
import zipfile
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import urlopen, Request

DATA_DIR = Path("nar_data")
DATA_DIR.mkdir(exist_ok=True)

def read_nar_zip(zip_path):
    """公式ZIP内のCSVを読み込む"""
    results = []

    with zipfile.ZipFile(zip_path) as archive:
        for filename in archive.namelist():
            if not filename.lower().endswith(".csv"):
                continue

            raw = archive.read(filename)

            for encoding in ("cp932", "utf-8-sig", "utf-8"):
                try:
                    content = raw.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                continue

            reader = csv.DictReader(io.StringIO(content))
            for row in reader:
                results.append(row)

    return results


def main():
    files = list(DATA_DIR.glob("*.zip"))

    if not files:
        print("公式CSV ZIPがまだありません。")
        print("ZIPを nar_data フォルダに入れてください。")
        return

    races = []

    for file in files:
        try:
            races.extend(read_nar_zip(file))
        except Exception as error:
            print(f"読み込み失敗: {file.name}: {error}")

    output = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "NAR official CSV",
        "race_count": len(races),
        "races": races
    }

    Path("nar_data.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"地方競馬データ {len(races)}件を保存しました。")


if __name__ == "__main__":
    main()
