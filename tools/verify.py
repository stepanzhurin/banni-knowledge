#!/usr/bin/env python3
"""Независимо проверяет опубликованный каталог и все ZIP-архивы."""
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
skills = catalog["skills"]
assert len(skills) == 30, f"Ожидалось 30 пакетов, найдено {len(skills)}"
assert len({x["id"] for x in skills}) == len(skills), "Повторяются id"
assert len({x["name"] for x in skills}) == len(skills), "Повторяются имена"

files_total = 0
bytes_total = 0
for item in skills:
    archive = ROOT / item["file"]
    raw = archive.read_bytes()
    assert len(raw) == item["bytes"], f"Неверный размер: {item['name']}"
    assert hashlib.sha256(raw).hexdigest() == item["sha256"], f"Неверный SHA-256: {item['name']}"
    with zipfile.ZipFile(archive) as zf:
        assert zf.testzip() is None, f"Повреждён ZIP: {item['name']}"
        members = zf.namelist()
        assert len(members) == item["files"], f"Неверное число файлов: {item['name']}"
        for member in members:
            p = PurePosixPath(member)
            assert not p.is_absolute() and ".." not in p.parts and "\\" not in member
            assert len(p.parts) == 2 and p.parts[0] == item["name"], f"Чужой путь: {member}"
            assert p.suffix.lower() == ".md", f"Не Markdown: {member}"
            assert zf.read(member).decode("utf-8").strip(), f"Пустой файл: {member}"
    files_total += len(members)
    bytes_total += len(raw)

assert not (set((ROOT / "packages").glob("*.zip")) - {ROOT / x["file"] for x in skills}), "Есть архивы вне каталога"
print(f"Проверено: {len(skills)} ZIP, {files_total} Markdown-файлов, {bytes_total} байт; SHA-256 совпадают.")
