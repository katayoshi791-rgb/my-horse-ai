
import json
import re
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

    left = image.crop((0, 0, width // 2, height))
    right = image.crop((width // 2, 0, width, height))

    return left, right


def run_ocr(image, config):
    return pytesseract.image_to_string(
        image,
        lang=LANGUAGE,
        config=config
    )


def extract_candidates(text, page_number, region):
    candidates = []
    lines = text.splitlines()

    for line_number, line in enumerate(lines, start=1):
        line = line.strip()

        if not line:
            continue

        # 走破タイムらしい文字列を探す
        times = re.findall(
            r"\d{1,2}:\d{2}\.\d",
            line
        )

        # タイムまたは着差らしい情報がない行は除外
        if not times:
            continue

        # 日本語を含まない行は除外
        if not re.search(r"[ぁ-んァ-ヶ一-龠]", line):
            continue

        candidates.append({
            "page": page_number,
            "region": region,
            "line_number": line_number,
            "provisional_order": len(candidates) + 1,
            "time_candidates": times,
            "raw_line": line,
            "verification": "未確認"
        })

    return candidates


def create_jra_data():
    pdf_path = find_pdf()

    print("読み込みPDF:", pdf_path.name)

    images = convert_from_path(
        str(pdf_path),
        dpi=DPI
    )

    pages = []
    all_candidates = []
    text_parts = []

    for page_number, image in enumerate(images, start=1):
        print(
            f"ページ処理中: {page_number}/{len(images)}"
        )

        left_image, right_image = split_page(image)

        regions = [
            ("left", left_image),
            ("right", right_image)
        ]

        page_data = {
            "page": page_number,
            "regions": []
        }

        for region_name, region_image in regions:
            normal_text = run_ocr(
                region_image,
                "--psm 6"
            )

            enhanced_text = run_ocr(
                preprocess_image(region_image),
                "--psm 6"
            )

            candidates = extract_candidates(
                normal_text,
                page_number,
                region_name
            )

            all_candidates.extend(candidates)

            page_data["regions"].append({
                "region": region_name,
                "normal_text": normal_text,
                "enhanced_text": enhanced_text,
                "candidate_count": len(candidates)
            })

            text_parts.append(
                f"\n===== PAGE {page_number} "
                f"{region_name.upper()} NORMAL =====\n"
                f"{normal_text}"
            )

            text_parts.append(
                f"\n===== PAGE {page_number} "
                f"{region_name.upper()} ENHANCED =====\n"
                f"{enhanced_text}"
            )

            print(
                f"{region_name}: "
                f"{len(candidates)}件の候補行を抽出"
            )

        pages.append(page_data)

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

        "status": "candidate_extraction_completed",

        "page_count": len(images),
        "candidate_count": len(all_candidates),

        "races": [],

        "candidate_rows": all_candidates,

        "message": (
            "OCR文字列から走破タイムを含む馬の候補行を抽出しました。"
            "着順・馬番・馬名はまだ確定していません。"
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

    print("--------------------")
    print("OCR処理完了")
    print("ページ数:", len(images))
    print("候補行数:", len(all_candidates))
    print("出力:", OUTPUT_FILE)
    print("--------------------")


if __name__ == "__main__":
    create_jra_data()
