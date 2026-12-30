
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
    for path in sorted(DATA_DIR.iterdir()):
        if not path.is_file():
            continue

        with path.open("rb") as f:
            if f.read(5) == b"%PDF-":
                return path

    raise FileNotFoundError("PDFが見つかりません")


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
    return image.point(
        lambda pixel: 255 if pixel > 175 else 0
    )


def split_page(image):
    width, height = image.size
    return (
        image.crop((0, 0, width // 2, height)),
        image.crop((width // 2, 0, width, height))
    )


def run_ocr(image):
    return pytesseract.image_to_string(
        image,
        lang=LANGUAGE,
        config="--psm 6"
    )


def normalize_line(line):
    line = line.replace("｜", "|")
    line = line.replace("I", "1")
    line = line.replace("l", "1")
    line = line.replace("Ｏ", "0")
    return line.strip()


def extract_horse(line, page, region, line_number):
    original = line.strip()
    line = normalize_line(original)

    # タイムがある行だけを対象にする
    time_match = re.search(
        r"(\d{1,2}:\d{2}\.\d)",
        line
    )

    if not time_match:
        return None

    # タイムより前の部分を調べる
    before_time = line[:time_match.start()]

    # 先頭付近の枠番・馬番を探す
    number_match = re.match(
        r"^\s*(\d{1,2})\s*[\| ]+\s*(\d{1,2})",
        before_time
    )

    if not number_match:
        number_match = re.match(
            r"^\s*(\d)(\d{1,2})\s+",
            before_time
        )

    if not number_match:
        return None

    bracket_number = int(number_match.group(1))
    horse_number = int(number_match.group(2))

    if not (1 <= bracket_number <= 8):
        return None

    if not (1 <= horse_number <= 18):
        return None

    # 馬名らしい日本語部分を抽出
    remaining = before_time[number_match.end():]

    name_match = re.search(
        r"([ァ-ヶー]{2,}|[一-龠ぁ-んァ-ヶー]{2,})",
        remaining
    )

    if not name_match:
        return None

    horse_name = name_match.group(1)

    # タイムより後ろからオッズ・人気を探す
    after_time = line[time_match.end():]

    odds_match = re.search(
        r"(\d{1,3}\.\d)\s*[①②③④⑤⑥⑦⑧⑨⑩]",
        after_time
    )

    odds = None
    popularity = None

    if odds_match:
        odds = float(odds_match.group(1))

        popularity_mark = re.search(
            r"[①②③④⑤⑥⑦⑧⑨⑩]",
            odds_match.group(0)
        )

        if popularity_mark:
            popularity = (
                "①②③④⑤⑥⑦⑧⑨⑩".index(
                    popularity_mark.group(0)
                ) + 1
            )

    return {
        "page": page,
        "region": region,
        "line_number": line_number,
        "frame_number": bracket_number,
        "horse_number": horse_number,
        "horse_name": horse_name,
        "time": time_match.group(1),
        "odds": odds,
        "popularity": popularity,
        "finish_order": None,
        "verification": "要確認",
        "raw_line": original
    }


def create_jra_data():
    pdf_path = find_pdf()

    print("PDF:", pdf_path.name)

    images = convert_from_path(
        str(pdf_path),
        dpi=DPI
    )

    all_horses = []
    text_parts = []
    page_count = len(images)

    for page_number, image in enumerate(images, start=1):
        print(f"処理中: {page_number}/{page_count}")

        left, right = split_page(image)

        for region_name, region_image in [
            ("left", left),
            ("right", right)
        ]:
            normal_text = run_ocr(region_image)

            enhanced_text = run_ocr(
                preprocess_image(region_image)
            )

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

            for line_number, line in enumerate(
                normal_text.splitlines(),
                start=1
            ):
                horse = extract_horse(
                    line,
                    page_number,
                    region_name,
                    line_number
                )

                if horse:
                    all_horses.append(horse)

    TEXT_FILE.write_text(
        "\n".join(text_parts),
        encoding="utf-8"
    )

    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "JRA PDF OCR",
        "source_file": pdf_path.name,
        "status": "horse_candidates_extracted",
        "page_count": page_count,
        "horse_count": len(all_horses),
        "races": [],
        "horses": all_horses,
        "message": (
            "馬番・馬名・タイム・オッズ・人気の候補を抽出。"
            "着順は未確定です。"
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

    print("----------------------")
    print("OCR完了")
    print("ページ数:", page_count)
    print("馬候補数:", len(all_horses))
    print("保存先:", OUTPUT_FILE)
    print("----------------------")


if __name__ == "__main__":
    create_jra_data()
