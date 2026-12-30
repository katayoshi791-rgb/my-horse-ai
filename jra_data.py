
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


def read_region(image, region_name):
    width, height = image.size

    if region_name == "left":
        cropped = image.crop(
            (0, 0, width // 2, height)
        )
    else:
        cropped = image.crop(
            (width // 2, 0, width, height)
        )

    text = pytesseract.image_to_string(
        cropped,
        lang=LANGUAGE,
        config="--psm 6"
    )

    return text


def create_jra_data():
    pdf_path = find_pdf()

    if pdf_path is None:
        raise FileNotFoundError(
            "jra_dataフォルダにPDFが見つかりません。"
        )

    images = convert_from_path(
        str(pdf_path),
        dpi=DPI
    )

    pages = []
    text_parts = []

    for page_number, image in enumerate(images, start=1):
        print(
            f"ページ処理中: {page_number}/{len(images)}"
        )

        left_text = read_region(image, "left")
        right_text = read_region(image, "right")

        pages.append({
            "page": page_number,
            "left_text": left_text,
            "right_text": right_text
        })

        text_parts.append(
            f"\n===== PAGE {page_number} LEFT =====\n"
            f"{left_text}"
        )

        text_parts.append(
            f"\n===== PAGE {page_number} RIGHT =====\n"
            f"{right_text}"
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
        "source": "JRA PDF OCR",
        "source_file": pdf_path.name,
        "status": "split_ocr_completed",
        "page_count": len(images),
        "race_count": 0,
        "races": [],
        "extracted_pages": pages,
        "message": (
            "PDFを左右に分割してOCRしました。"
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
    print("ページ数:", len(images))
    print("抽出文字数:", len(extracted_text))
    print("左右分割OCRが完了しました。")


if __name__ == "__main__":
    create_jra_data()
