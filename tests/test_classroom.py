import os
import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import judge0, judge0_ide, sandbox, storage, upstream
from app.checks import static_checks
from app.language_examples import language_examples
from app.main import (COURSES, AssemblySubmission, ConsoleSubmission, Submission,
                      assembly_view, console_run, course_languages, review, starter)


class ClassroomTests(unittest.TestCase):
    def test_python_fixes(self):
        for source in ("if True\n    print(1)", "count = 1\nprint(coutn)"):
            with self.subTest(source=source):
                issue = static_checks(source, "python")[0]
                self.assertIsNotNone(issue["candidate"])
                self.assertEqual(static_checks(issue["candidate"], "python"), [])

    def test_five_syntax_errors(self):
        samples = {"python": "if True\n    pass", "c": "int main(){return 1}",
                   "cpp": "int main(){return 1}", "java": "class A { int n = ; }",
                   "javascript": "const n = ;"}
        for lang, source in samples.items():
            with self.subTest(language=lang):
                issues = static_checks(source, lang)
                self.assertTrue(issues)
                self.assertEqual(issues[0]["line"], 1)

    def test_notebook_dedup_and_isolation(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, "DB", Path(folder) / "test.db"):
            storage.initialize()
            issues = static_checks("print(missing)", "python")
            for _ in range(2):
                storage.save("student-a", "python", "free", "print(missing)", issues)
            self.assertEqual(len(storage.all_entries("student-a")), 1)
            self.assertEqual(storage.all_entries("student-b"), [])

    def test_practice_progress_dedupes_the_course_and_tracks_best_grade(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, "DB", Path(folder) / "test.db"):
            storage.initialize()
            storage.save("student-a", "c", "maximum", "", [], {"score": 3, "passed": True})
            storage.save("student-a", "c", "maximum", "", [], {"score": 2, "passed": False})
            self.assertEqual(storage.practice_progress("student-a"), [
                {"course": "maximum", "language": "c", "attempts": 2, "best_score": 3, "completed": True}])
            self.assertEqual(storage.practice_progress("student-b"), [])

    def test_judge0_protocol(self):
        source = "print(12)"
        def fake_request(path, payload=None):
            if path == "/languages":
                return [{"id": 1, "name": "Python (2.7.17)"}, {"id": 2, "name": "Python (3.12.5)"}]
            if path.startswith("/submissions?"):
                self.assertEqual(payload["language_id"], 2)
                self.assertEqual(base64.b64decode(payload["source_code"]).decode(), source)
                self.assertFalse(payload["enable_network"])
                return {"token": "test-token"}
            self.assertIn("test-token", path)
            return {"status": {"id": 3}, "stdout": "MTIK", "time": "0.012"}
        with patch.object(judge0, "request", side_effect=fake_request):
            result = judge0.execute("python", source, [{"stdin": "5"}])
            self.assertEqual(result["runs"][0]["stdout"], "12\n")

    @unittest.skipUnless(os.getenv("CLASSROOM_TEST_SANDBOX"), "requires the local Docker image")
    def test_independent_programs(self):
        java = ("package lesson; public class Score { public static void main(String[] args) { "
                "System.out.println(new java.util.Scanner(System.in).nextInt() * 2); } }")
        result = sandbox.execute("java", java, [{"stdin": "14"}])
        self.assertEqual(result["runs"][0]["stdout"].strip(), "28")
        limited = sandbox.execute("python", "while True:\n    pass", [{"stdin": ""}])
        self.assertTrue(limited["runs"][0]["timeout"])

    @unittest.skipUnless(os.getenv("CLASSROOM_TEST_SANDBOX"), "requires the local Docker image")
    def test_course_matrix(self):
        for course, exercise in COURSES.items():
            for lang in course_languages(course):
                with self.subTest(course=course, language=lang):
                    source = starter(lang, course)
                    result = review(Submission(language=lang, course=course, code=source))
                    self.assertEqual(len(result["cases"]), len(exercise["cases"]), result)
                    self.assertFalse(result["grade"]["passed"])
                    self.assertTrue(result["hints"])
                    issue = next(x for x in result["issues"] if x.get("verified"))
                    self.assertEqual(issue["verified"], len(exercise["cases"]))
                    self.assertNotEqual(issue["candidate"], source)
                    print(course, lang, "repair verified", flush=True)

    def test_local_source_library_blocks_parent_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            repo = base / "sample"
            repo.mkdir()
            (repo / "README.md").write_text("Example repository", encoding="utf-8")
            (base / "outside.txt").write_text("outside the selected repository", encoding="utf-8")
            manifest = base / "manifest.json"
            manifest.write_text('{"projects":[{"id":"sample","folder":"sample"}]}', encoding="utf-8")
            with patch.object(upstream, "ROOT", base), patch.object(upstream, "MANIFEST", manifest):
                self.assertEqual(upstream.list_files("sample", "", 0)["items"][0]["name"], "README.md")
                self.assertEqual(upstream.read_file("sample", "README.md")["code"], "Example repository")
                with self.assertRaises(upstream.SnapshotError):
                    upstream.read_file("sample", "../outside.txt")

    @unittest.skipUnless(os.getenv("CLASSROOM_TEST_SANDBOX"), "requires the local Docker image")
    def test_all_console_languages(self):
        for language, sample in language_examples().items():
            with self.subTest(language=language):
                outcome = console_run(ConsoleSubmission(**sample))
                self.assertIsNotNone(outcome["run"], outcome)
                self.assertEqual(outcome["run"]["code"], 0, outcome)
                self.assertEqual(outcome["run"]["stdout"].split(), sample["expected"].split(), outcome)
                print(language, "console verified", flush=True)

    @unittest.skipUnless(os.getenv("CLASSROOM_TEST_SANDBOX"), "requires the local Docker image")
    def test_upstream_execution_tools(self):
        example = judge0_ide.example()
        outcome = console_run(ConsoleSubmission(**example))
        self.assertEqual(outcome["run"]["stdout"], "12\n5\nNO\n")
        exact = console_run(ConsoleSubmission(language="python", code="import sys\nprint(repr(sys.stdin.read()))",
                                              stdin="no final newline"))
        self.assertEqual(exact["run"]["stdout"], "'no final newline'\n")
        assembly = assembly_view(AssemblySubmission(language="c", code="int square(int x) {\n  return x*x;\n}\n"))
        self.assertFalse(assembly["failed"])
        self.assertTrue(any(row["line"] == 2 for row in assembly["lines"]))
