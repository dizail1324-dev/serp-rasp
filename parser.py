import io
import json
import re
import time
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SOURCE = "https://serp-koll.ru/images/ep/k2/rasp2.xlsx"
ROOT = Path(__file__).resolve().parent
GROUPS_DIR = ROOT / "groups"
HISTORY_DIR = ROOT / "history"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
T = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
MONTHS = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
}


def download():
    last_error = None
    for _ in range(3):
        try:
            request = urllib.request.Request(
                SOURCE, headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read()
        except Exception as error:
            last_error = error
            time.sleep(5)
    raise last_error


def column_letter(number):
    letters = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def clean(text):
    return " ".join(text.split())


def cell_value(cell, strings):
    kind = cell.get("t")
    if kind == "inlineStr":
        return "".join(node.text or "" for node in cell.iter(T))
    value = cell.find("m:v", NS)
    if value is None:
        return ""
    if kind == "s":
        return strings[int(value.text)]
    return value.text or ""


def read_cells(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        strings = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            strings = [
                "".join(node.text or "" for node in item.iter(T))
                for item in root.findall("m:si", NS)
            ]
        sheet_name = next(
            (name for name in names if name.startswith("xl/worksheets/sheet")),
            None,
        )
        if sheet_name is None:
            raise RuntimeError("в xlsx нет листа")
        sheet = ET.fromstring(archive.read(sheet_name))

    cells = {}
    for cell in sheet.iter(
        "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"
    ):
        reference = cell.get("r")
        if reference:
            cells[reference] = clean(cell_value(cell, strings))
    return cells


TIME_RE = re.compile(r"^\d{1,2}[.:]\d{2}\s*-\s*\d{1,2}[.:]\d{2}$")


def find_header_row(cells):
    for row in range(1, 9):
        columns = [
            cells.get(f"{column_letter(index)}{row}", "") for index in range(4, 30)
        ]
        filled = [group for group in columns if group]
        time_cell = cells.get(f"C{row}", "")
        if len(filled) >= 3 and not TIME_RE.match(time_cell):
            return row
    raise RuntimeError("в таблице не найдены группы")


def find_date(cells):
    last_row = max(
        int(reference[1:])
        for reference in cells
        if re.fullmatch(r"A\d+", reference)
    )
    for row in range(2, last_row + 1):
        value = cells.get(f"A{row}", "")
        if any(month in value.lower() for month in MONTHS):
            return value
    return ""


def find_title(cells):
    for reference in ("A1", "B1"):
        value = cells.get(reference, "")
        if value:
            return value
    return ""


def build_schedules(cells):
    header_row = find_header_row(cells)
    date = find_date(cells)

    groups = []
    for index in range(4, 30):
        group = cells.get(f"{column_letter(index)}{header_row}", "")
        if group:
            groups.append((group, column_letter(index)))
    if not groups:
        raise RuntimeError("в таблице не найдены группы")

    slots = []
    class_hours = []
    current_time = ""
    for row in range(header_row + 1, header_row + 40):
        time_value = cells.get(f"C{row}", "")
        texts = {column: cells.get(f"{column}{row}", "") for _, column in groups}
        if TIME_RE.match(time_value):
            current_time = time_value
            slots.append((row, current_time, True))
        elif any(texts.values()):
            if current_time:
                slots.append((row, current_time, False))
            else:
                class_hours.append(row)

    if not slots:
        raise RuntimeError("в таблице не найдены пары")

    times = list(dict.fromkeys(time for _, time, _ in slots if time))

    schedules = {}
    for group, column in groups:
        lines = [date, f"группа {group}"]
        for row in class_hours:
            room = cells.get(f"{column}{row}", "")
            if room:
                lines.append(f"8.45-9.30 {room}")
        for time_value in times:
            timed_texts = []
            untimed_texts = []
            seen = set()
            for row, row_time, has_time in slots:
                if row_time != time_value:
                    continue
                text = cells.get(f"{column}{row}", "")
                if not text or text in seen:
                    continue
                seen.add(text)
                (timed_texts if has_time else untimed_texts).append(text)
            if not timed_texts and not untimed_texts:
                continue
            if timed_texts:
                lines.append(f"{time_value} {timed_texts[0]}")
                lines.extend(timed_texts[1:])
            lines.extend(f"- {text}" for text in untimed_texts)
        schedules[group] = "\n".join(lines).rstrip() + "\n"

    return groups, schedules


def resolve_date(display_date):
    match = re.search(r"(\d{1,2})\s*[.,]?\s*([а-яё]+)", display_date, re.IGNORECASE)
    if not match:
        raise RuntimeError(f"не удалось разобрать дату: {display_date}")
    day = int(match.group(1))
    month = MONTHS.get(match.group(2).lower())
    if not month:
        raise RuntimeError(f"неизвестный месяц: {match.group(2)}")

    today = (datetime.now(timezone.utc) + timedelta(hours=3)).date()
    candidates = []
    for offset in (-1, 0, 1):
        try:
            candidates.append(date(today.year + offset, month, day))
        except ValueError:
            continue
    if not candidates:
        raise RuntimeError(f"некорректная дата: {display_date}")
    return min(candidates, key=lambda candidate: abs((candidate - today).days))


def write_json(path, value):
    text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def write_history(iso_date, display_date, schedules):
    HISTORY_DIR.mkdir(exist_ok=True)
    write_json(
        HISTORY_DIR / f"{iso_date}.json",
        {"date": iso_date, "title": display_date, "groups": schedules},
    )

    index_path = HISTORY_DIR / "index.json"
    try:
        entries = (
            json.loads(index_path.read_text(encoding="utf-8"))
            if index_path.exists()
            else []
        )
    except (json.JSONDecodeError, OSError):
        entries = []
    if not isinstance(entries, list):
        entries = []
    entries = [
        entry
        for entry in entries
        if isinstance(entry, dict) and entry.get("date") != iso_date
    ]
    entries.append({"date": iso_date, "title": display_date})
    entries.sort(key=lambda entry: entry["date"], reverse=True)
    write_json(index_path, entries)


def main():
    cells = read_cells(download())
    display_date = find_date(cells)
    iso_date = resolve_date(display_date).isoformat()
    groups, schedules = build_schedules(cells)

    GROUPS_DIR.mkdir(exist_ok=True)
    for old in GROUPS_DIR.glob("*.txt"):
        if old.stem not in schedules:
            old.unlink()
    for group, text in schedules.items():
        (GROUPS_DIR / f"{group}.txt").write_text(text, encoding="utf-8")

    meta = {
        "title": find_title(cells),
        "date": display_date,
        "iso_date": iso_date,
        "groups": [group for group, _ in groups],
        "source": SOURCE,
    }
    write_json(ROOT / "schedule.json", meta)
    write_history(iso_date, display_date, schedules)
    print(f"{find_title(cells)}: {len(groups)} групп, {iso_date}")


if __name__ == "__main__":
    main()
