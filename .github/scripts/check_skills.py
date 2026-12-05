"""Library checks for every pull request: skill front matter, relative links, privacy.

Standard library only. Exit 1 with one line per problem.

Optional: a newline- or comma-separated list of private names (employers, clients)
can be supplied in the PRIVATE_TERMS environment variable (for example from a
repository secret) so the names themselves never appear in this public repo.

Work documents (office standards, client or job files, real site data, and
credentials) must never be committed here. This checker also blocks common
work-file types and secret patterns. Put synthetic exceptions in
.github/privacy-allowlist.txt.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT_SUFFIXES = {".md", ".json", ".yml", ".yaml", ".txt", ".py"}
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", "node_modules"}
# Job, plan, office-standard and credential files must stay out of this public repo.
FORBIDDEN_SUFFIXES = {
    ".dwg", ".dxf", ".dgn", ".pdf", ".xlsx", ".xls", ".csv",
    ".shp", ".dbf", ".shx", ".lin", ".ctb", ".pc3",
    ".doc", ".docx", ".ppt", ".pptx",
    ".zip", ".rar", ".7z", ".gpkg", ".mdb", ".sqlite",
    ".env", ".pem", ".key", ".p12", ".pfx",
}
ALLOWLIST_PATH = Path(".github/privacy-allowlist.txt")

FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
LINK = re.compile(r"\]\(([^)\s]+)\)")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\d.])\(?\d{3}\)?[ .-]?\d{3}-\d{4}(?!\d)")
# Real-looking projected coordinates: values in western-Canada UTM ranges with non-zero decimals
# that are not within 50 m of a round thousand (synthetic fixtures use round values).
COORD = re.compile(r"(?<![\d.])(\d{6,7})\.(\d{2,3})(?![\d])")
SECRET = re.compile(
    r"-----BEGIN (?:RSA |OPENSSH |EC |DSA |PGP )?PRIVATE KEY-----"
    r"|ghp_[A-Za-z0-9]{36,}"
    r"|gho_[A-Za-z0-9]{36,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|sk-live-[A-Za-z0-9]{20,}"
    r"|AKIA[0-9A-Z]{16}"
)
ALLOW_EMAIL_DOMAINS = ("anthropic.com", "example.com", "example.org", "example.invalid", "example.net")


def real_looking(whole: str, frac: str) -> bool:
    value = int(whole)
    in_range = 200_000 <= value <= 800_000 or 5_000_000 <= value <= 6_700_000
    return in_range and int(frac) != 0 and 50 <= value % 1000 <= 950


def load_allowlist(root: Path) -> tuple[set[str], set[str]]:
    """Return (allowed relative paths, allowed emails) from the optional allowlist file."""
    paths: set[str] = set()
    emails: set[str] = set()
    path = root / ALLOWLIST_PATH
    if not path.is_file():
        return paths, emails
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("email:"):
            emails.add(line.split(":", 1)[1].strip().lower())
        elif line.lower().startswith("path:"):
            paths.add(line.split(":", 1)[1].strip().replace("\\", "/"))
        else:
            paths.add(line.replace("\\", "/"))
    return paths, emails


def text_files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and not (SKIP_DIRS & set(p.parts)):
            yield p


def relative_posix(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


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


def check_forbidden_files(root: Path, allowed_paths: set[str] | None = None) -> list[str]:
    allowed_paths = allowed_paths or set()
    problems = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or (SKIP_DIRS & set(p.parts)):
            continue
        rel = relative_posix(root, p)
        if rel in allowed_paths:
            continue
        if p.suffix.lower() in FORBIDDEN_SUFFIXES:
            problems.append(f"{rel}: work-document file type {p.suffix.lower()} is not allowed in this public repository")
    return problems


def skip_privacy_path(root: Path, path: Path) -> bool:
    rel_parts = path.relative_to(root).parts
    if path.resolve() == Path(__file__).resolve():
        return True
    # Checker tests may include deliberate negative examples.
    if rel_parts[:1] == (".github",) and path.suffix == ".py":
        return True
    return False


def check_privacy(
    root: Path,
    private_terms: list[str],
    allowed_emails: set[str] | None = None,
) -> list[str]:
    problems = []
    terms = [t.strip() for t in private_terms if t.strip()]
    allowed_emails = {e.lower() for e in (allowed_emails or set())}
    for p in text_files(root):
        if skip_privacy_path(root, p):
            continue
        rel = p.relative_to(root)
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for e in EMAIL.findall(line):
                if e.lower() in allowed_emails:
                    continue
                if not e.lower().endswith(ALLOW_EMAIL_DOMAINS):
                    problems.append(f"{rel}:{n}: email address")
            if PHONE.search(line):
                problems.append(f"{rel}:{n}: phone number")
            for whole, frac in COORD.findall(line):
                if real_looking(whole, frac):
                    problems.append(f"{rel}:{n}: real-looking coordinate {whole}.{frac} (use round synthetic values)")
            if SECRET.search(line):
                problems.append(f"{rel}:{n}: credential or private key")
            low = line.lower()
            for term in terms:
                if re.search(rf"\b{re.escape(term.lower())}\b", low):
                    problems.append(f"{rel}:{n}: private term")
    return problems


def run_checks(root: Path, private_terms: list[str] | None = None) -> list[str]:
    terms = private_terms if private_terms is not None else re.split(r"[\n,]", os.environ.get("PRIVATE_TERMS", ""))
    allowed_paths, allowed_emails = load_allowlist(root)
    problems = []
    if (root / "skills").is_dir():
        problems += check_front_matter(root)
        problems += check_links(root)
    problems += check_forbidden_files(root, allowed_paths)
    problems += check_privacy(root, terms, allowed_emails)
    return problems


def main() -> int:
    problems = run_checks(ROOT)
    for line in problems:
        print(line)
    print(f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
