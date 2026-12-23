#!/usr/bin/env python3
"""Проверка структуры Markdown-баг-репорта.

Скрипт проверяет только наличие и заполненность обязательных полей.
Он не оценивает достоверность, полноту и качество формулировок — это задача ревьюера.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REQUIRED_FIELDS = [
    "Severity",
    "Priority",
    "Окружение",
    "Предусловия",
    "Шаги воспроизведения",
    "Ожидаемый результат",
    "Фактический результат",
]

ALLOWED_SEVERITY = {
    "blocker",
    "critical",
    "high",
    "major",
    "medium",
    "minor",
    "low",
    "trivial",
}

ALLOWED_PRIORITY = {
    "highest",
    "high",
    "medium",
    "low",
    "lowest",
    "critical",
}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
TABLE_FIELD_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", re.MULTILINE)
NUMBERED_STEP_RE = re.compile(r"^\s*\d+[.)]\s+\S", re.MULTILINE)


def parse_sections(text: str) -> dict[str, str]:
    """Вернуть содержимое разделов Markdown, сгруппированное по названию заголовка."""
    lines = text.splitlines()
    headings: list[tuple[int, int, str]] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
        if match:
            headings.append((index, len(match.group(1)), match.group(2).strip()))

    sections: dict[str, str] = {}
    for position, (start, _level, title) in enumerate(headings):
        end = len(lines)
        for next_start, next_level, _next_title in headings[position + 1 :]:
            if next_level <= _level:
                end = next_start
                break
        else:
            end = len(lines)
        body = "\n".join(lines[start + 1 : end]).strip()
        key = title.rstrip(":").casefold()
        sections[key] = f"{sections[key]}\n{body}".strip() if key in sections else body
    return sections


def parse_table_fields(text: str) -> dict[str, str]:
    """Собрать поля из простых Markdown-таблиц вида | Поле | Значение |."""
    fields: dict[str, str] = {}
    for name, value in TABLE_FIELD_RE.findall(text):
        name = name.strip().rstrip(":").casefold()
        value = value.strip()
        if name and value and value != "---":
            fields.setdefault(name, value)
    return fields


def lint_text(text: str) -> tuple[list[str], list[str]]:
    """Проверить текст баг-репорта и вернуть (ошибки, предупреждения)."""
    errors: list[str] = []
    warnings: list[str] = []

    title = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    if not title or not title.group(1).strip():
        errors.append("Не найден заголовок баг-репорта (строка вида '# BUG-001 — ...').")

    sections = parse_sections(text)
    table_fields = parse_table_fields(text)

    values: dict[str, str] = {}
    for field in REQUIRED_FIELDS:
        value = sections.get(field.casefold()) or table_fields.get(field.casefold())
        values[field] = (value or "").strip()
        if not values[field]:
            errors.append(f"Не заполнено обязательное поле: {field}.")
        elif values[field].strip(" -—`") == "":
            errors.append(f"Пустое значение обязательного поля: {field}.")

    for field, allowed in (("Severity", ALLOWED_SEVERITY), ("Priority", ALLOWED_PRIORITY)):
        value = values[field]
        if value:
            normalized = re.split(r"[\s(]", value.strip())[0].casefold()
            if normalized not in allowed:
                errors.append(
                    f"{field}: недопустимое значение {value!r}. "
                    f"Ожидается одно из: {', '.join(sorted(allowed))}."
                )

    steps = values["Шаги воспроизведения"]
    if steps:
        if not NUMBERED_STEP_RE.search(steps):
            errors.append("Шаги воспроизведения должны содержать нумерованный список.")
        elif len(NUMBERED_STEP_RE.findall(steps)) < 2:
            warnings.append("В шагах воспроизведения меньше двух шагов — проверьте достаточность.")

    if "{{" in text or "}}" in text:
        warnings.append("В тексте остались плейсхолдеры вида {{...}}.")

    if not re.search(r"evidence|доказательств|вложени|скриншот|лог", text, re.IGNORECASE):
        warnings.append("Не найдено упоминание evidence: скриншота, лога или вложения.")

    return errors, warnings


def lint_file(path: Path) -> tuple[list[str], list[str]]:
    return lint_text(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Проверить структуру одного или нескольких Markdown-баг-репортов."
    )
    parser.add_argument("files", nargs="+", help="Пути к .md файлам баг-репортов")
    args = parser.parse_args()

    has_errors = False
    for raw_path in args.files:
        path = Path(raw_path)
        if not path.is_file():
            print(f"ERROR: {path}: файл не найден", file=sys.stderr)
            has_errors = True
            continue

        errors, warnings = lint_file(path)
        if errors:
            has_errors = True
            print(f"FAIL {path} — ошибок: {len(errors)}")
            for error in errors:
                print(f"  ERROR: {error}")
        else:
            print(f"OK   {path} — структура корректна")

        for warning in warnings:
            print(f"  WARN: {warning}")

    return 1 if has_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
