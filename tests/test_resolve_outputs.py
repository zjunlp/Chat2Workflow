import json
import unittest
from pathlib import Path

from resolve_outputs import validate_outputs


ROOT = Path(__file__).resolve().parents[1]
CHECKS = json.loads((ROOT / "dataset/check_pass_stage.json").read_text(encoding="utf-8"))
RULES = json.loads((ROOT / "dataset/check_resolve_stage.json").read_text(encoding="utf-8"))


def check(task, test, **outputs):
    return validate_outputs(outputs, CHECKS[task], RULES.get(task, {}), test)


class ResolveOutputsTest(unittest.TestCase):
    def test_file_rules_reference_declared_outputs(self):
        for task, rules in RULES.items():
            with self.subTest(task=task):
                row = CHECKS[task]
                names = row["output_var"]
                if isinstance(names[0], list):
                    for test in ("test1", "test2", "test3"):
                        index = row["output_var_index"][test]
                        self.assertIs(type(index), int)
                        self.assertIn(index, range(len(names)))
                    names = set().union(*names)
                self.assertLessEqual(rules.keys(), set(names))

    def test_minutes_need_pdf_and_speeches_need_docx(self):
        for task, expected in [
            ("MeetingSummary_1", [".pdf", ".pdf", ".pdf"]),
            ("MeetingSummary_2", [".docx", ".pdf", ".docx"]),
        ]:
            for i, wanted in enumerate(expected, 1):
                for ext in (".pdf", ".md", ".docx"):
                    with self.subTest(task=task, test=i, ext=ext):
                        result = check(task, f"test{i}", result="text", file=[{"extension": ext}])
                        self.assertEqual(result, {"result": "text"} if ext == wanted else None)

    def test_text_only_and_file_branches_are_not_interchangeable(self):
        article = dict(
            topic="topic", target_length=600, style="style",
            target_audience="readers", production="article",
        )
        for task, text_test, text, other, key, ext in [
            ("HomeworkGrading_2", "test3", {"result": "essay"}, {"result": "history"}, "picture", ".png"),
            ("Creation_2", "test3", article, {"production": "story"}, "cover", ".png"),
            ("HTML_3", "test1", {"result": "Invalid"}, {"result": "page"}, "html", ".html"),
        ]:
            for test in ("test1", "test2", "test3"):
                with self.subTest(task=task, test=test):
                    with_file = {**other, key: [{"extension": ext}]}
                    self.assertEqual(check(task, test, **text), text if test == text_test else None)
                    self.assertEqual(check(task, test, **with_file), None if test == text_test else other)
                    self.assertIsNone(check(task, test, **{key: {"extension": ext}}))
                    self.assertIsNone(check(task, test, **other, **{key: {"extension": ".txt"}}))
        self.assertIsNone(check("Creation_2", "test3", production="article"))

    def test_branches_with_the_same_file_need_different_text_fields(self):
        png = {"extension": ".png"}
        for test in ("test1", "test2", "test3"):
            with self.subTest(test=test):
                diagram = dict(mermaid_code="code", mermaid_pic=png)
                self.assertIsNone(check("Mermaid_2", test, **diagram))
                self.assertEqual(
                    check("Mermaid_2", test, **diagram, summary="text"),
                    {"mermaid_code": "code", "summary": "text"},
                )

                story = dict(production="story", cover=png)
                article = dict(production="article", style="style", cover=png)
                expected = {"production": "article", "style": "style"}
                self.assertEqual(
                    check("Creation_3", test, **story),
                    {"production": "story"} if test == "test1" else None,
                )
                self.assertEqual(check("Creation_3", test, **article), None if test == "test1" else expected)

    def test_single_file_and_nonempty_lists(self):
        docx = {"extension": ".docx"}
        for value in (docx, [docx], [docx, docx]):
            self.assertEqual(check("BookCharacter_2", "test1", biography=value), {})
        for value in (None, {}, "file.docx", [], [None], [{}], [docx, "bad"], [docx, {"extension": ".pdf"}]):
            with self.subTest(value=value):
                self.assertIsNone(check("BookCharacter_2", "test1", biography=value))

    def test_all_required_outputs_must_be_present(self):
        pdf = {"extension": ".pdf"}
        self.assertIsNone(check("ContractReview_3", "test1", pdf_file=pdf))
        self.assertIsNone(check("ContractReview_3", "test1", pdf_file=pdf, docx_file=[]))
        self.assertEqual(check("ContractReview_3", "test1", pdf_file=pdf, docx_file={"extension": ".docx"}), {})
        self.assertIsNone(check("StoryPPT_3", "test1", pptx={"extension": ".pptx"}))
        self.assertIsNone(check("Creation_3", "test1", production="story"))

    def test_text_only_task(self):
        self.assertEqual(check("FormulaOCR_1", "test1", latex="x"), {"latex": "x"})

    def test_error_notebook_png_upload(self):
        for task in ("ErrorNotebook_1", "ErrorNotebook_2"):
            source = CHECKS[task]["test1"]["source"]
            self.assertEqual(source["mime_type"], "image/png")
            with (ROOT / "case_files" / source["value"]).open("rb") as image:
                self.assertEqual(image.read(8), b"\x89PNG\r\n\x1a\n")
