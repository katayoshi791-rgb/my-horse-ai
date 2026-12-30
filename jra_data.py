
import json
from datetime import datetime, timezone
from pathlib import Path

from pdf2image import convert_from_path
from PIL import ImageOps, ImageEnhance, ImageFilter
import pytesseract

DATA_DIR = Path("jra_data")
OUTPUT_FILE = Path("jra_data.json")
TEXT_FILE = Path("jra_extracted.txt")

DPI = 400
LANGUAGE = "jpn"


def find_pdf():
    if not DATA_DIR.exists():
        raise FileNotFoundError("jra_dataフォルダがありません。")

    for path in sorted(DATA_DIR.iterdir()):
        if not path.is_file():
            continue

        with path.open("rb") as f:
            if f.read(5) == b"%PDF-":
                return path

    raise FileNotFoundError(
        "jra_dataフォルダにPDFが見つかりません。"
    )


def preprocess_image(image):
    image = ImageOps.grayscale(image)

    image = ImageEnhance.Contrast(image).enhance(2.0)

    image = ImageEnhance.Sharpness(image).enhance(2.0)

    image = image.filter(
        ImageFilter.UnsharpMask(
            radius=2,
            percent=150,
            threshold=3
        )
    )

    image = image.point(
        lambda pixel: 255 if pixel > 175 else 0
    )

    return image


def split_page(image):
    width, height = image.size

    left = image.crop(
        (0, 0, width // 2, height)
    )

    right = image.crop(
        (width // 2, 0, width, height)
    )

    return left, right


def run_ocr(image, config):
    return pytesseract.image_to_string(
        image,
        lang=LANGUAGE,
        config=config
    )


def read_region(image, region_name):
    processed = preprocess_image(image)

    normal_text = run_ocr(
        image,
        "--psm 6"
    )

    enhanced_text = run_ocr(
        processed,
        "--psm 6"
    )

    return {
        "region": region_name,
        "normal_text": normal_text,
        "enhanced_text": enhanced_text
    }


def create_jra_data():
    pdf_path = find_pdf()

    print("読み込みPDF:", pdf_path.name)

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

        left_image, right_image = split_page(image)

        left_result = read_region(
            left_image,
            "left"
        )

        right_result = read_region(
            right_image,
            "right"
        )

        pages.append({
            "page": page_number,
            "left": left_result,
            "right": right_result
        })

        for result in [left_result, right_result]:
            text_parts.append(
                f"\n===== PAGE {page_number} "
                f"{result['region'].upper()} NORMAL =====\n"
                f"{result['normal_text']}"
            )

            text_parts.append(
                f"\n===== PAGE {page_number} "
                f"{result['region'].upper()} ENHANCED =====\n"
                f"{result['enhanced_text']}"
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
        "status": "enhanced_ocr_completed",
        "page_count": len(images),
        "race_count": 0,
        "races": [],
        "extracted_pages": pages,
        "message": (
            "左右分割・白黒強調OCRが完了しました。"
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

    print("ページ数:", len(images))
    print("抽出文字数:", len(extracted_text))
    print("OCR処理が完了しました。")


if __name__ == "__main__":
    create_jra_data()
