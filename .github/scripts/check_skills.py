"""Library checks for every pull request: skill front matter, relative links, privacy.

Standard library only. Exit 1 with one line per problem.

Optional: a newline- or comma-separated list of private names (employers, clients)
can be supplied in the PRIVATE_TERMS environment variable (for example from a
repository secret) so the names themselves never appear in this public repo.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT_SUFFIXES = {".md", ".json", ".yml", ".yaml", ".txt", ".py"}
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "node_modules"}

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
LINK = re.compile(r"\]\(([^)\s]+)\)")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\d.])\(?\d{3}\)?[ .-]?\d{3}-\d{4}(?!\d)")
# Real-looking projected coordinates: values in western-Canada UTM ranges with non-zero decimals
# that are not within 50 m of a round thousand (synthetic fixtures use round values).
COORD = re.compile(r"(?<![\d.])(\d{6,7})\.(\d{2,3})(?![\d])")
ALLOW_EMAIL_DOMAINS = ("anthropic.com", "example.com", "example.org", "example.invalid", "example.net")


def real_looking(whole: str, frac: str) -> bool:
    value = int(whole)
    in_range = 200_000 <= value <= 800_000 or 5_000_000 <= value <= 6_700_000
    return in_range and int(frac) != 0 and 50 <= value % 1000 <= 950


def text_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and not (SKIP_DIRS & set(p.parts)):
            yield p


def check_front_matter(root: Path) -> list[str]:
    problems = []
    for skill in sorted((root / "skills").glob("*/SKILL.md")):
        rel = skill.relative_to(root)
        m = FRONT_MATTER.match(skill.read_text(encoding="utf-8"))
        if not m:
            problems.append(f"{rel}: missing front matter")
            continue
        fields = dict(re.findall(r"^([a-z_]+):\s*(.*)$", m.group(1), re.M))
        if fields.get("name") != skill.parent.name:
            problems.append(f"{rel}: name {fields.get('name')!r} does not match folder {skill.parent.name!r}")
        desc = fields.get("description", "")
        if not desc:
            problems.append(f"{rel}: description missing")
        elif len(desc) > 1024:
            problems.append(f"{rel}: description longer than 1024 characters")
        if not re.fullmatch(r"\d+\.\d+\.\d+", fields.get("version", "")):
            problems.append(f"{rel}: version missing or not MAJOR.MINOR.PATCH")
    return problems


def check_links(root: Path) -> list[str]:
    problems = []
    for p in text_files(root):
        if p.suffix != ".md":
            continue
        for target in LINK.findall(p.read_text(encoding="utf-8")):
            if re.match(r"[a-z]+:", target) or target.startswith("#"):
                continue
            path = target.split("#", 1)[0]
            if path and not (p.parent / path).exists():
                problems.append(f"{p.relative_to(root)}: broken link {target}")
    return problems


def check_privacy(root: Path, private_terms: list[str]) -> list[str]:
    problems = []
    terms = [t.strip() for t in private_terms if t.strip()]
    for p in text_files(root):
        if p.resolve() == Path(__file__).resolve() or ".github" in p.relative_to(root).parts[:1] and p.suffix == ".py":
            continue
        rel = p.relative_to(root)
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for e in EMAIL.findall(line):
                if not e.lower().endswith(ALLOW_EMAIL_DOMAINS):
                    problems.append(f"{rel}:{n}: email address")
            if PHONE.search(line):
                problems.append(f"{rel}:{n}: phone number")
            for whole, frac in COORD.findall(line):
                if real_looking(whole, frac):
                    problems.append(f"{rel}:{n}: real-looking coordinate {whole}.{frac} (use round synthetic values)")
            low = line.lower()
            for term in terms:
                if re.search(rf"\b{re.escape(term.lower())}\b", low):
                    problems.append(f"{rel}:{n}: private term")
    return problems


def main() -> int:
    terms = re.split(r"[\n,]", os.environ.get("PRIVATE_TERMS", ""))
    problems = check_front_matter(ROOT) + check_links(ROOT) + check_privacy(ROOT, terms)
    for line in problems:
        print(line)
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
