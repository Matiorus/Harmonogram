import csv
import json
import re
import sys
from pathlib import Path


def parse_hours(duration_str: str) -> float:
    """Konwertuje zapis np. '1h00m' lub '2h30m' na float (np. 1.0, 2.5)."""
    s = (duration_str or "").strip()
    m = re.match(r"^(\d+)h(\d+)m$", s, re.IGNORECASE)
    if m:
        return round(int(m.group(1)) + int(m.group(2)) / 60.0, 2)
    m2 = re.match(r"^(\d+(?:[.,]\d+)?)h?$", s, re.IGNORECASE)
    if m2:
        return round(float(m2.group(1).replace(",", ".")), 2)
    return 0.0


def infer_form(group: str, subject: str, remarks: str) -> str:
    """Wyznacza formę zajęć ('Wyk', 'Labor', 'Cw') na podstawie grupy, przedmiotu i uwag."""
    g = (group or "").lower()
    subj = (subject or "").lower()
    if "wyk" in g:
        return "Wyk"
    if "lab" in g or "projekt indywidualny" in subj:
        return "Labor"
    return "Cw"


def csv_to_schedule_json(csv_path: str, json_path: str) -> list[dict]:
    records = []
    current_date = None
    current_day = ""

    # Obsługa kodowania UTF-8 oraz Windows-1250
    for enc in ("utf-8-sig", "cp1250", "latin1"):
        try:
            with open(csv_path, "r", encoding=enc) as f:
                lines = f.readlines()
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError(f"Nie udalo sie odczytac kodowania pliku: {csv_path}")

    reader = csv.reader(lines, delimiter=";")
    for row in reader:
        if not row:
            continue
        cells = [c.strip() for c in row]
        first_cell = cells[0] if cells else ""

        # Nagłówek daty: "Data Zajec: 2026.09.26 sobota"
        m_date = re.search(r"Data Zaj[eę][cć]:\s*(\d{4}\.\d{2}\.\d{2})\s*(\S+)?", first_cell, re.IGNORECASE)
        if m_date:
            current_date = m_date.group(1).replace(".", "-")
            current_day = (m_date.group(2) or "").lower()
            continue

        # Wiersz zajęć ma godzinę rozpoczęcia w kolumnie 1 (index 1)
        if current_date and len(cells) >= 7 and re.match(r"^\d{1,2}:\d{2}$", cells[1]):
            time_from = cells[1]
            time_to = cells[2]
            duration_raw = cells[3]
            group = cells[4]
            subject = cells[5]
            room_raw = cells[6]
            remarks = cells[8] if len(cells) > 8 else ""

            is_online = (
                "distance learning" in remarks.lower()
                or "distance learning" in room_raw.lower()
                or not room_raw
            )
            room = "Distance learning" if (is_online and not room_raw) else (room_raw or "Distance learning")
            building = (
                "Distance learning"
                if is_online or room == "Distance learning"
                else room.split()[0]
            )

            records.append({
                "date": current_date,
                "day": current_day,
                "time": f"{time_from}-{time_to}" if time_to else time_from,
                "hours": parse_hours(duration_raw),
                "room": room,
                "building": building,
                "form": infer_form(group, subject, remarks),
                "subject": subject,
                "group": group,
            })

    with open(json_path, "w", encoding="utf-8") as out:
        json.dump(records, out, ensure_ascii=False, indent=2)

    return records


if __name__ == "__main__":
    data = csv_to_schedule_json("Planyv1.Csv", "schedule.json")
