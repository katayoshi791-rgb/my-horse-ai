
import json
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber

DATA_DIR = Path("jra_data")
OUTPUT_FILE = Path("jra_data.json")
TEXT_FILE = Path("jra_extracted.txt")


def find_pdf():
    for path in DATA_DIR.iterdir():
        if not path.is_file():
            continue

        if path.suffix.lower() == ".pdf" or path.suffix == "":
            with path.open("rb") as f:
                if f.read(5) == b"%PDF-":
                    return path

    return None


def create_jra_data():
    pdf_path = find_pdf()

    if pdf_path is None:
        raise FileNotFoundError(
            "jra_dataフォルダにPDFが見つかりません。"
        )

    pages = []
    text_parts = []

    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""

            pages.append({
                "page": number,
                "text": text
            })

            text_parts.append(
                f"\n===== PAGE {number} =====\n{text}"
            )

    extracted_text = "\n".join(text_parts)

    TEXT_FILE.write_text(
        extracted_text,
        encoding="utf-8"
    )

    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "JRA official PDF",
        "source_file": pdf_path.name,
        "status": "text_extracted",
        "page_count": len(pages),
        "race_count": 0,
        "races": [],
        "extracted_pages": pages,
        "message": (
            "PDFの文字抽出が完了しました。"
            "レース情報の解析は次の段階で行います。"
        )
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("PDF:", pdf_path.name)
    print("ページ数:", len(pages))
    print("抽出文字数:", len(extracted_text))
    print("JRA PDFの文字抽出が完了しました。")


if __name__ == "__main__":
    create_jra_data()
