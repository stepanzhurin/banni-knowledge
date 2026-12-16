#!/usr/bin/env python3
"""Собирает подписанные ZIP-пакеты и каталог Банни. Личные данные не используются."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from content_humanities import HUMANITIES
from content_languages import LANGUAGES

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "knowledge"
PACKAGES = ROOT / "packages"
CATALOG = ROOT / "catalog.json"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def language_files(item: dict) -> dict[str, str]:
    name = item["name"]
    return {
        "README.md": f"""# {name}

{item['summary']}

## Когда выбирать

{item['use']}

## Устройство языка

- **Парадигма:** {item['paradigm']}.
- **Типизация:** {item['typing']}.
- **Исполнение:** {item['runtime']}.
- **Расширения файлов:** `{item['extensions']}`.

## Первый пример

```{item['code_lang']}
{item['hello']}
```

Этот справочник — опорный конспект, а не полная официальная документация. Перед использованием незнакомой библиотеки сверяй её версию с документацией.
""",
        "01 Синтаксис.md": f"""# {name}: основной синтаксис

## Значения и переменные

```{item['code_lang']}
{item['variables']}
```

## Ветвления и циклы

```{item['code_lang']}
{item['control']}
```

## Функции

```{item['code_lang']}
{item['functions']}
```

## Важные правила

{item['rules']}
""",
        "02 Данные и ошибки.md": f"""# {name}: данные, ошибки и параллельная работа

## Коллекции и структуры данных

```{item['code_lang']}
{item['collections']}
```

## Обработка ошибок

```{item['code_lang']}
{item['errors']}
```

## Асинхронность или параллельность

```{item['code_lang']}
{item['concurrency']}
```

{item['concurrency_note']}
""",
        "03 Инструменты и практика.md": f"""# {name}: инструменты и практика

## Инструменты и экосистема

{item['tools']}

## Типичные ошибки

{item['pitfalls']}

## Упражнения

1. Напиши программу, которая принимает два значения и выводит результат обработки.
2. Раздели решение на небольшие функции; добавь проверку неверного ввода.
3. Сохрани список результатов в подходящей коллекции и выведи его.
4. Добавь 3–5 проверок: обычный случай, границы и ошибка.
5. Оформи запуск одной понятной командой и короткую инструкцию.

## Перед сдачей программы

- Пример запускается в чистой папке.
- Нет паролей, токенов и личных данных в исходниках.
- Ошибки не скрыты пустым обработчиком.
- Проверены граничные значения и нехватка входных данных.
- Зависимости и их версии записаны.
""",
    }


def collect_entries() -> list[dict]:
    entries = []
    for item in HUMANITIES:
        entries.append({**item, "files": item["files"]})
    for item in LANGUAGES:
        entries.append({**item, "files": language_files(item)})
    return entries


def safe_name(value: str) -> bool:
    return bool(value) and value not in {".", ".."} and "\\" not in value and "/" not in value and ":" not in value


def build() -> dict:
    SOURCE.mkdir(exist_ok=True)
    PACKAGES.mkdir(exist_ok=True)
    for old in PACKAGES.glob("*.zip"):
        old.unlink()
    skills = []
    for item in collect_entries():
        if not safe_name(item["name"]):
            raise ValueError(f"Небезопасное имя навыка: {item['name']!r}")
        folder = SOURCE / item["name"]
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
        for relative, text in item["files"].items():
            target = folder / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text.strip() + "\n", encoding="utf-8")
        archive = PACKAGES / f"{item['id']}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for file in sorted(folder.rglob("*.md")):
                relative = file.relative_to(folder).as_posix()
                info = zipfile.ZipInfo(f"{item['name']}/{relative}", FIXED_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                zf.writestr(info, file.read_bytes())
        raw = archive.read_bytes()
        with zipfile.ZipFile(archive) as zf:
            assert zf.testzip() is None, archive
            for member in zf.namelist():
                parts = Path(member).parts
                assert member.endswith(".md") and ".." not in parts and not member.startswith("/")
        skills.append({
            "id": item["id"],
            "name": item["name"],
            "category": item["category"],
            "description": item["description"],
            "keywords": item["keywords"],
            "file": f"packages/{item['id']}.zip",
            "version": 1,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "files": len(item["files"]),
        })
    catalog = {
        "schema_version": 1,
        "repository": "stepanzhurin/banni-knowledge",
        "branch": "main",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "skills": skills,
    }
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return catalog


if __name__ == "__main__":
    result = build()
    print(f"Готово: {len(result['skills'])} ZIP-пакетов, {sum(x['bytes'] for x in result['skills'])} байт")
    for item in result["skills"]:
        print(f"{item['name']}: {item['files']} файлов, {item['bytes']} байт, {item['sha256'][:12]}…")
