
import json
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_FILE = Path("jra_data.json")


def create_jra_data():
    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "JRA public information",
        "status": "not_connected",
        "message": (
            "JRA公開データの取得方法を検証中。"
            "未取得の情報は予想に使用しません。"
        ),
        "races": []
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("JRAデータ保存ファイルを準備しました。")


if __name__ == "__main__":
    create_jra_data()
