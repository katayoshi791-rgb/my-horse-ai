
import json
from datetime import datetime, timezone
from pathlib import Path

from pdf2image import convert_from_path
import pytesseract

DATA_DIR = Path("jra_data")
OUTPUT_FILE = Path("jra_data.json")
TEXT_FILE = Path("jra_extracted.txt")

DPI = 300
LANGUAGE = "jpn"


def find_pdf():
    for path in DATA_DIR.iterdir():
        if not path.is_file():
            continue

        with path.open("rb") as f:
            if f.read(5) == b"%PDF-":
                return path

    return None


def extract_pdf_text(pdf_path):
    pages = []
    text_parts = []

    images = convert_from_path(
        str(pdf_path),
        dpi=DPI
    )

    for number, image in enumerate(images, start=1):
        text = pytesseract.image_to_string(
            image,
            lang=LANGUAGE,
            config="--psm 6"
        )

        pages.append({
            "page": number,
            "text": text
        })

        text_parts.append(
            f"\n===== PAGE {number} =====\n{text}"
        )

        print(f"OCR完了: {number}/{len(images)}ページ")

    return pages, "\n".join(text_parts)


def create_jra_data():
    pdf_path = find_pdf()

    if pdf_path is None:
        raise FileNotFoundError(
            "jra_dataフォルダにPDFが見つかりません。"
        )

    pages, extracted_text = extract_pdf_text(pdf_path)

    TEXT_FILE.write_text(
        extracted_text,
        encoding="utf-8"
    )

    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "JRA PDF OCR",
        "source_file": pdf_path.name,
        "status": "ocr_completed",
        "page_count": len(pages),
        "race_count": 0,
        "races": [],
        "extracted_pages": pages,
        "message": (
            "日本語OCRが完了しました。"
            "レース情報の構造化は未完了です。"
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
    print("JRA OCR処理が完了しました。")


if __name__ == "__main__":
    create_jra_data()
