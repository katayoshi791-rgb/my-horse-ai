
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

# 今回のPDFは1～6ページがレース結果
RESULT_PAGE_LIMIT = 6

POPULARITY_MARKS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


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
    line = line.replace("Ｏ", "0")
    return line.strip()


def extract_numbers(line):
    # 枠番・馬番の候補
    match = re.match(
        r"^\s*(\d{1,2})\s*\|\s*(\d{1,2})",
        line
    )

    if not match:
        match = re.match(
            r"^\s*(\d)(\d{1,2})\s+",
            line
        )

    if not match:
        return None

    frame = int(match.group(1))
    horse = int(match.group(2))

    if not 1 <= frame <= 8:
        return None

    if not 1 <= horse <= 18:
        return None

    return frame, horse, match.end()


def extract_time(line):
    # 通常のタイム形式
    matches = list(
        re.finditer(
            r"(?<!\d)(\d{1,2}):(\d{2})\.(\d)",
            line
        )
    )

    if not matches:
        return None, ["タイムを読み取れません"]

    match = matches[-1]

    minutes = int(match.group(1))
    seconds = int(match.group(2))
    tenth = match.group(3)

    raw_time = match.group(0)
    warnings = []

    # 競走タイムとして不自然な値を警告
    if minutes >= 10 or seconds >= 60:
        warnings.append("タイムの数値が不自然")

        # OCRで先頭に余分な1が入った可能性を検査
        if (
            minutes == 11
            and seconds < 60
            and match.group(1).startswith("11")
        ):
            corrected_time = (
                "1:" + match.group(2) + "." + tenth
            )
            warnings.append("先頭の1を除いた補正候補あり")
            return corrected_time, warnings

        return raw_time, warnings

    return raw_time, warnings


def extract_odds_and_popularity(after_time):
    odds = None
    popularity = None

    # 例：12.0、12. 0、8.6
    odds_matches = list(
        re.finditer(
            r"(?<!\d)(\d{1,3})\s*\.\s*(\d)(?!\d)",
            after_time
        )
    )

    if odds_matches:
        # 最後の数字列に近いオッズ候補を採用
        for match in odds_matches:
            remaining = after_time[match.end():]

            popularity_match = re.search(
                r"[①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳]",
                remaining
            )

            if popularity_match:
                odds = float(
                    match.group(1) + "." + match.group(2)
                )
                popularity = (
                    POPULARITY_MARKS.index(
                        popularity_match.group(0)
                    ) + 1
                )
                return odds, popularity

        # 人気マークが見つからなくてもオッズ候補を残す
        match = odds_matches[-1]
        odds = float(
            match.group(1) + "." + match.group(2)
        )

    return odds, popularity


def extract_horse(line, page, region, line_number):
    original = line.strip()
    normalized = normalize_line(original)

    number_data = extract_numbers(normalized)

    if not number_data:
        return None

    frame_number, horse_number, name_start = number_data

    time_match = re.search(
        r"\d{1,2}:\d{2}\.\d",
        normalized
    )

    if not time_match:
        return None

    # 馬名候補は馬番の直後からタイムの直前まで
    name_area = normalized[name_start:time_match.start()]

    name_match = re.search(
        r"([ァ-ヶー]{2,}|[一-龠ぁ-んァ-ヶー]{2,})",
        name_area
    )

    if not name_match:
        return None

    horse_name = name_match.group(1)

    extracted_time, warnings = extract_time(normalized)

    after_time = normalized[time_match.end():]

    odds, popularity = extract_odds_and_popularity(
        after_time
    )

    if odds is None:
        warnings.append("オッズ未取得")

    if popularity is None:
        warnings.append("人気未取得")

    if len(horse_name) < 3:
        warnings.append("馬名を要確認")

    return {
        "page": page,
        "region": region,
        "line_number": line_number,
        "frame_number": frame_number,
        "horse_number": horse_number,
        "horse_name": horse_name,
        "time": extracted_time,
        "odds": odds,
        "popularity": popularity,
        "finish_order": None,
        "verification": (
            "要確認" if warnings else "候補抽出済み"
        ),
        "warnings": warnings,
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

            # 7・8ページは集計ページとして馬データ化しない
            if page_number > RESULT_PAGE_LIMIT:
                continue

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

    warning_count = sum(
        1 for horse in all_horses
        if horse["warnings"]
    )

    data = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "source": "JRA PDF OCR",
        "source_file": pdf_path.name,
        "status": "horse_candidates_extracted",
        "page_count": page_count,
        "result_page_limit": RESULT_PAGE_LIMIT,
        "horse_count": len(all_horses),
        "warning_count": warning_count,
        "races": [],
        "horses": all_horses,
        "message": (
            "1～6ページから馬データ候補を抽出。"
            "7ページ以降は馬データ化の対象外。"
            "着順は未確定。"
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
    print("総ページ数:", page_count)
    print("結果ページ:", min(page_count, RESULT_PAGE_LIMIT))
    print("馬候補数:", len(all_horses))
    print("要確認件数:", warning_count)
    print("保存先:", OUTPUT_FILE)
    print("----------------------")


if __name__ == "__main__":
    create_jra_data()
