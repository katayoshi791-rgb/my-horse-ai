
import json
from datetime import datetime, timezone
from pathlib import Path

DATA_FILE = Path("data.json")


def create_data():
    """
    JRA・地方競馬のデータ保存形式を準備する。
    取得元が確認できたデータだけを登録する。
    """

    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "sources": {
            "JRA": {
                "status": "not_connected",
                "message": "公式データ取得方法の確認待ち"
            },
            "NAR": {
                "status": "not_connected",
                "message": "公式CSV取得方法の確認待ち"
            }
        },
        "races": []
    }

    DATA_FILE.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("data.json を更新しました")


if __name__ == "__main__":
    create_data()
