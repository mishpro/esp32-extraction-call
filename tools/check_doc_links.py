#!/usr/bin/env python3
"""Проверка ссылок на изображения в документации.

Обходит plan/*.md и README/AGENTS в корне, вытаскивает пути к .svg/.png
и падает, если файла нет. Черновики (drafts/) и архив (legacy/) не
проверяются: они не участвуют в работе.

Запуск:  server/.venv/bin/python tools/check_doc_links.py
         (или любой python3, зависимостей нет)
Код возврата: 0 — всё на месте, 1 — есть битые ссылки.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = sorted((ROOT / "plan").glob("*.md")) + [ROOT / "README.md", ROOT / "AGENTS.md"]

PATTERN = re.compile(r"(?:plan/|img/)?[A-Za-z0-9_./-]*\.(?:svg|png)")


def resolve(token: str) -> pathlib.Path | None:
    if token.startswith("plan/"):
        return ROOT / token
    if token.startswith("img/"):
        return ROOT / "plan" / token
    if "/" in token:
        return ROOT / token
    # голое имя файла: ищем только в plan/img
    hits = list((ROOT / "plan" / "img").rglob(token))
    return hits[0] if hits else None


def main() -> int:
    problems = []
    for doc in DOCS:
        if not doc.exists():
            problems.append((doc, "<файл документации отсутствует>"))
            continue
        text = doc.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            # только строки, где путь стоит в обратных кавычках или в ссылке
            for token in PATTERN.findall(line):
                if token in {"image.png"}:
                    continue
                target = resolve(token)
                if target is None or not target.exists():
                    problems.append((doc, f"{lineno}: {token}"))

    if problems:
        print("битые ссылки на изображения:")
        for doc, info in problems:
            print(f"  {doc.relative_to(ROOT)}  {info}")
        return 1
    print(f"проверено документов: {len(DOCS)}, битых ссылок нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
