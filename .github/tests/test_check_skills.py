"""The library check catches broken skills, broken links and private details."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "check_skills", Path(__file__).resolve().parents[1] / "scripts" / "check_skills.py")
cs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cs)


def skill(root, name, front, body="# Skill\n"):
    d = root / "skills" / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(f"---\n{front}\n---\n{body}", encoding="utf-8")


class FrontMatter(unittest.TestCase):
    def test_good_skill_passes(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            skill(root, "ok", "name: ok\ndescription: Use when testing.\nversion: 1.0.0")
            self.assertEqual(cs.check_front_matter(root), [])

    def test_missing_version_wrong_name_and_empty_description(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            skill(root, "a", "name: b\ndescription:")
            problems = " ".join(cs.check_front_matter(root))
            self.assertIn("does not match folder", problems)
            self.assertIn("description missing", problems)
            self.assertIn("version missing", problems)


class Links(unittest.TestCase):
    def test_broken_relative_link_reported_and_urls_ignored(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            skill(root, "a", "name: a\ndescription: x\nversion: 1.0.0",
                  "[ok](https://example.org) [gone](references/missing.md) [anchor](#top)\n")
            problems = cs.check_links(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("references/missing.md", problems[0])


class Privacy(unittest.TestCase):
    def scan(self, text, terms=()):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "doc.md").write_text(text, encoding="utf-8")
            return cs.check_privacy(root, list(terms))

    def test_real_coordinate_phone_and_email_flagged(self):
        self.assertTrue(self.scan("pin at 5792413.87 N, 460051.07 E"))
        self.assertTrue(self.scan("Office: (555) 010-0199"))
        self.assertTrue(self.scan("contact someone@company.ca"))

    def test_synthetic_values_pass(self):
        self.assertEqual(self.scan("control 500000.00, 6000000.00, 510000.01, 1234567.890, (1000, 200)"), [])
        self.assertEqual(self.scan("author synthetic-account@example.invalid"), [])

    def test_private_terms_from_environment(self):
        self.assertTrue(self.scan("The user's Acmecorp reference", ["Acmecorp"]))
        self.assertEqual(self.scan("The user's in-house reference", ["Acmecorp"]), [])

    def test_secret_patterns_flagged(self):
        self.assertTrue(self.scan("-----BEGIN OPENSSH PRIVATE KEY-----"))
        self.assertTrue(self.scan("token ghp_" + ("a" * 36)))


class ForbiddenFiles(unittest.TestCase):
    def test_job_file_types_flagged_and_allowlist_honoured(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "jobs").mkdir()
            (root / "jobs" / "plan.dxf").write_text("0\n", encoding="utf-8")
            (root / "notes.md").write_text("ok\n", encoding="utf-8")
            problems = cs.check_forbidden_files(root, set())
            self.assertTrue(any("plan.dxf" in p for p in problems))
            allowed = cs.check_forbidden_files(root, {"jobs/plan.dxf"})
            self.assertEqual(allowed, [])

    def test_allowlist_file_is_read(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / ".github").mkdir()
            (root / ".github" / "privacy-allowlist.txt").write_text(
                "path:fixtures/example.csv\nemail:contact@office.example\n", encoding="utf-8")
            (root / "fixtures").mkdir()
            (root / "fixtures" / "example.csv").write_text("a,b\n", encoding="utf-8")
            (root / "doc.md").write_text("write contact@office.example\n", encoding="utf-8")
            paths, emails = cs.load_allowlist(root)
            self.assertIn("fixtures/example.csv", paths)
            self.assertEqual(cs.check_forbidden_files(root, paths), [])
            self.assertEqual(cs.check_privacy(root, [], emails), [])


class WholeRepository(unittest.TestCase):
    def test_repository_is_clean(self):
        self.assertEqual(cs.run_checks(cs.ROOT, []), [])


if __name__ == "__main__":
    unittest.main()
