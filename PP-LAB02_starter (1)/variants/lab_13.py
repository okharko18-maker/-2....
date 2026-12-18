"""Лабораторна PP-LAB02. Варіант 13: Оренда авто.

Конвертер «CSV -> очищення -> JSON» і «JSON -> CSV».
Стовпці CSV: brand, klass, days, price_per_day, insurance.
Похідне поле: total.

Запуск:
    python variants/lab_13.py data.csv            # підсумок за файлом
    python variants/lab_13.py data.csv out.json   # конвертація CSV -> JSON
    python variants/lab_13.py data.json out.csv   # конвертація JSON -> CSV
"""

import csv
import io
import json
import math
import os
import re
import sys

COLUMNS = ["brand", "klass", "days", "price_per_day", "insurance"]
OUT_COLUMNS = COLUMNS + ["total"]
KLASSES = ("економ", "комфорт", "бізнес")
YES_NO = {"так": True, "ні": False}
INSURANCE_RATE = 1.1

_INT_RE = re.compile(r"[+-]?\d+", re.ASCII)


def _parse_int(text: str) -> int | None:
    """Повертає ціле число з рядка або None, якщо рядок не є цілим."""
    if _INT_RE.fullmatch(text):
        return int(text)
    return None


def _parse_float(text: str) -> float | None:
    """Повертає скінченне дійсне число з рядка або None."""
    if not text or "_" in text:
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def clean_record(raw: dict) -> dict | str:
    """Перевіряє один рядок CSV (словник рядків); повертає запис із типами або текст першої помилки."""
    values = {}
    for col in COLUMNS:
        value = raw.get(col)
        values[col] = "" if value is None else str(value).strip()

    brand = values["brand"]
    if not brand:
        return "Порожнє поле brand"

    klass = values["klass"].lower()
    if klass not in KLASSES:
        return "Поле klass має бути одним із: економ, комфорт, бізнес"

    days = _parse_int(values["days"])
    if days is None or not 1 <= days <= 60:
        return "Поле days має бути цілим числом від 1 до 60"

    price = _parse_float(values["price_per_day"])
    if price is None or price <= 0:
        return "Поле price_per_day має бути числом більше 0"

    insurance_text = values["insurance"].lower()
    if insurance_text not in YES_NO:
        return "Поле insurance має бути «так» або «ні»"
    insurance = YES_NO[insurance_text]

    total = round(days * price * (INSURANCE_RATE if insurance else 1), 2)
    return {
        "brand": brand,
        "klass": klass,
        "days": days,
        "price_per_day": price,
        "insurance": insurance,
        "total": total,
    }


def load_csv(path: str) -> tuple[list[dict], list[str]]:
    """Читає CSV (UTF-8, DictReader); повертає (коректні записи, помилки)."""
    records: list[dict] = []
    errors: list[str] = []
    with open(path, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != COLUMNS:
            return [], ["Помилка: некоректний заголовок"]
        number = 0
        for row in reader:
            raw = {col: row.get(col) for col in COLUMNS}
            if all(value is None or not str(value).strip() for value in raw.values()):
                continue
            number += 1
            result = clean_record(raw)
            if isinstance(result, str):
                errors.append(f"Рядок {number}: {result}")
            else:
                records.append(result)
    return records, errors


def to_json_text(records: list[dict]) -> str:
    """Повертає JSON-текст за структурою картки (indent=2, ensure_ascii=False)."""
    return json.dumps({"records": records}, indent=2, ensure_ascii=False)


def from_json_text(text: str) -> list[dict]:
    """Відновлює записи з JSON-тексту; помилки — ValueError із текстом картки."""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        raise ValueError("Некоректний JSON") from None
    if not isinstance(data, dict) or not isinstance(data.get("records"), list):
        raise ValueError("Відсутній ключ records")
    records = data["records"]
    for record in records:
        for col in COLUMNS:
            if not isinstance(record, dict) or col not in record:
                raise ValueError(f"Відсутнє поле {col}")
    return records


def to_csv_text(records: list[dict]) -> str:
    """Повертає CSV-текст із заголовком за форматом картки."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(OUT_COLUMNS)
    for rec in records:
        writer.writerow([
            rec["brand"],
            rec["klass"],
            rec["days"],
            f"{float(rec['price_per_day']):.2f}",
            "так" if rec["insurance"] else "ні",
            f"{float(rec['total']):.2f}",
        ])
    return buffer.getvalue()


def convert(src: str, dst: str) -> str:
    """Конвертує файл CSV у JSON або JSON у CSV; повертає підсумковий рядок."""
    ext = os.path.splitext(src)[1].lower()
    if ext == ".csv":
        records, errors = load_csv(src)
        with open(dst, "w", encoding="utf-8") as file:
            file.write(to_json_text(records))
        written, skipped = len(records), len(errors)
        read = written + skipped
    elif ext == ".json":
        with open(src, encoding="utf-8") as file:
            records = from_json_text(file.read())
        with open(dst, "w", newline="", encoding="utf-8") as file:
            file.write(to_csv_text(records))
        read = written = len(records)
        skipped = 0
    else:
        raise ValueError("Непідтримуваний формат")
    return f"Прочитано: {read}, записано: {written}, пропущено: {skipped}"


def summarize(records: list[dict]) -> dict:
    """Повертає підсумки за групами за правилами картки."""
    groups: dict[str, list[float]] = {}
    for rec in records:
        groups.setdefault(rec["klass"], []).append(float(rec["total"]))
    result = {}
    for key, values in groups.items():
        total = sum(values)
        result[key] = {
            "count": len(values),
            "sum": round(total, 2),
            "mean": round(total / len(values), 2),
        }
    return result


def main(argv: list[str] | None = None) -> int:
    """Консольна обгортка: підсумок за файлом або конвертація."""
    args = sys.argv[1:] if argv is None else argv
    if not args or len(args) > 2:
        print("Використання: python lab_13.py <вхідний файл> [вихідний файл]")
        return 2
    src = args[0]
    try:
        if len(args) == 2:
            print(convert(src, args[1]))
            return 0
        ext = os.path.splitext(src)[1].lower()
        if ext == ".csv":
            records, errors = load_csv(src)
        elif ext == ".json":
            with open(src, encoding="utf-8") as file:
                records, errors = from_json_text(file.read()), []
        else:
            raise ValueError("Непідтримуваний формат")
    except FileNotFoundError:
        print(f"Файл не знайдено: {src}")
        return 1
    except ValueError as exc:
        print(f"Помилка: {exc}")
        return 1

    print(f"Коректних записів: {len(records)}, помилок: {len(errors)}")
    for message in errors:
        print(message)
    for klass, stats in summarize(records).items():
        print(f"{klass}: {stats}")
    return 0


if __name__ == "__main__":
    sys.exit(main())