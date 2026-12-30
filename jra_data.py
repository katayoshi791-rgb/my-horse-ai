
import json
import re
from pathlib import Path
from datetime import datetime, timezone

import pytesseract
from pdf2image import convert_from_path


# =========================
# 設定
# =========================

DATA_DIR = Path("jra_data")
OUTPUT_FILE = Path("jra_data.json")
TEXT_DIR = DATA_DIR / "ocr_text"

DPI = 400
OCR_LANGUAGE = "jpn"

# 今回のPDFは全8ページ中、1～6ページがレース結果
RESULT_PAGE_LIMIT = 6


# =========================
# PDFを探す
# =========================

def find_pdf_files():
    files = []

    if not DATA_DIR.exists():
        return files

    for path in DATA_DIR.iterdir():
        if not path.is_file():
            continue

        try:
            with open(path, "rb") as f:
                if f.read(5) == b"%PDF-":
                    files.append(path)
        except Exception:
            pass

    return sorted(files)


# =========================
# OCR
# =========================

def ocr_image(image):
    return pytesseract.image_to_string(
        image,
        lang=OCR_LANGUAGE,
        config="--psm 6"
    )


def get_page_regions(page):
    width, height = page.size

    left = page.crop((0, 0, width // 2, height))
    right = page.crop((width // 2, 0, width, height))

    return {
        "left": left,
        "right": right
    }


# =========================
# 馬番・枠番の抽出
# =========================

def extract_numbers(line):
    patterns = [
        r"^\s*(\d{1,2})\s*[|｜Il!\]\[]\s*(\d{1,2})",
        r"^\s*(\d)(\d{1,2})\s+"
    ]

    for pattern in patterns:
        match = re.search(pattern, line)

        if match:
            frame = int(match.group(1))
            horse = int(match.group(2))

            if 1 <= frame <= 8 and 1 <= horse <= 18:
                return frame, horse

    return None, None


# =========================
# タイムの抽出
# =========================

def extract_time(line):
    corrected = False

    match = re.search(
        r"(?<!\d)(\d{1,2}):(\d{2}\.\d)",
        line
    )

    if not match:
        return None, corrected

    value = match.group(0)

    # OCRで 1:56.3 が 21:56.3 と読まれるケース
    if value.startswith("21:"):
        value = "1:" + value[3:]
        corrected = True

    return value, corrected


# =========================
# 馬名の抽出
# =========================

def extract_horse_name(line):
    # 馬番・枠番部分を取り除く
    patterns = [
        r"^\s*\d{1,2}\s*[|｜Il!\]\[]\s*\d{1,2}\s*",
        r"^\s*\d\d?\d?\s+"
    ]

    cleaned = line

    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned, count=1)
        if cleaned != line:
            break

    # 性別・年齢の記載位置を探す
    match = re.search(
        r"(牡|牝|騙|セ)\s*\d",
        cleaned
    )

    if match:
        name = cleaned[:match.start()]
    else:
        name = cleaned[:30]

    name = re.sub(r"[|｜\[\]{}]", "", name)
    name = name.strip(" 　\t")

    return name if name else None


# =========================
# 馬の行を抽出
# =========================

def extract_horses(text, page_number, region):
    horses = []
    lines = text.splitlines()

    race_number = (page_number - 1) * 2
    if region == "left":
        race_number += 1
    else:
        race_number += 2

    for line_number, line in enumerate(lines, start=1):
        frame, horse_number = extract_numbers(line)

        if horse_number is None:
            continue

        time, corrected = extract_time(line)
        name = extract_horse_name(line)

        warnings = []

        if not name:
            warnings.append("馬名を抽出できない")

        if not time:
            warnings.append("タイムを抽出できない")

        if corrected:
            warnings.append("OCRタイム補正済み")

        horses.append({
            "page": page_number,
            "region": region,
            "race_number": race_number,
            "line_number": line_number,
            "frame_number": frame,
            "horse_number": horse_number,
            "horse_name": name,
            "time": time,
            "odds": None,
            "popularity": None,
            "finish_order": None,
            "verification": "要確認",
            "warnings": warnings,
            "raw_line": line.strip()
        })

    return horses


# =========================
# レースごとの検査
# =========================

def build_race_reports(horses):
    reports = []

    for race_number in range(1, 13):
        race_horses = [
            h for h in horses
            if h["race_number"] == race_number
        ]

        numbers = [
            h["horse_number"]
            for h in race_horses
            if h["horse_number"] is not None
        ]

        duplicates = sorted({
            n for n in numbers
            if numbers.count(n) > 1
        })

        unique_numbers = sorted(set(numbers))

        missing = []

        if unique_numbers:
            missing = [
                n for n in range(1, max(unique_numbers) + 1)
                if n not in unique_numbers
            ]

        warnings = []

        if duplicates:
            warnings.append("馬番の重複あり")

        if missing:
            warnings.append("馬番の欠番候補あり")

        if not race_horses:
            warnings.append("馬の行を抽出できていない")

        reports.append({
            "race_number": race_number,
            "page": (race_number + 1) // 2,
            "region": "left" if race_number % 2 == 1 else "right",
            "extracted_horse_count": len(race_horses),
            "unique_horse_count": len(unique_numbers),
            "horse_numbers": unique_numbers,
            "duplicate_numbers": duplicates,
            "possible_missing_numbers": missing,
            "warnings": warnings
        })

    return reports


# =========================
# メイン処理
# =========================

def create_jra_data():
    DATA_DIR.mkdir(exist_ok=True)
    TEXT_DIR.mkdir(exist_ok=True)

    pdf_files = find_pdf_files()

    if not pdf_files:
        raise FileNotFoundError(
            "jra_dataフォルダにPDFが見つかりません。"
        )

    all_horses = []
    total_corrected = 0
    pdf_results = []

    for pdf_path in pdf_files:
        print(f"処理中: {pdf_path.name}")

        pages = convert_from_path(
            str(pdf_path),
            dpi=DPI
        )

        for page_index, page in enumerate(pages):
            page_number = page_index + 1

            regions = get_page_regions(page)

            for region_name, image in regions.items():
                text = ocr_image(image)

                text_path = (
                    TEXT_DIR /
                    f"{pdf_path.stem}_page{page_number}_{region_name}.txt"
                )

                text_path.write_text(
                    text,
                    encoding="utf-8"
                )

                if page_number > RESULT_PAGE_LIMIT:
                    continue

                horses = extract_horses(
                    text,
                    page_number,
                    region_name
                )

                all_horses.extend(horses)

        pdf_results.append({
            "file": pdf_path.name,
            "page_count": len(pages)
        })

    # タイム補正数
    for horse in all_horses:
        if "OCRタイム補正済み" in horse["warnings"]:
            total_corrected += 1

    # 馬番の重複検査
    race_reports = build_race_reports(all_horses)

    # 全体の警告数
    warning_count = sum(
        len(horse["warnings"])
        for horse in all_horses
    )

    warning_count += sum(
        len(race["warnings"])
        for race in race_reports
    )

    result = {
        "updated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "source": "JRA official result PDF OCR",

        "status": "ocr_completed",

        "pdf_files": pdf_results,

        "horse_count": len(all_horses),

        "warning_count": warning_count,

        "corrected_time_count": total_corrected,

        "race_count": len(race_reports),

        "races": race_reports,

        "horses": all_horses
    }

    OUTPUT_FILE.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("JRA OCR処理完了")
    print(f"抽出馬数: {len(all_horses)}")
    print(f"警告数: {warning_count}")
    print(f"タイム補正数: {total_corrected}")

    for race in race_reports:
        print(
            f"{race['race_number']}R: "
            f"{race['extracted_horse_count']}頭抽出 "
            f"馬番={race['horse_numbers']} "
            f"警告={race['warnings']}"
        )


if __name__ == "__main__":
    create_jra_data()
