import unittest

from noesis.citations import verify
from noesis.requirements_qa import direct_answer


class RequirementQuestionTests(unittest.TestCase):
    question = "Does FDM always require support removal?"

    def source(self, text):
        return {"text": text, "title": "Guide", "page": "page 16", "page_index": 15, "document": "guide"}

    def test_wrapped_clause_remains_citable(self):
        sentence = "FDM may require support\nremoval, while SLS requires cooling."
        item, statement = direct_answer(self.question, [self.source("Other information. " + sentence)])
        self.assertEqual(statement, "FDM may require support removal.")
        self.assertEqual(item["page_index"], 15)
        accepted, rejected = verify([dict(id=1, quote=item["quote"], claim=statement)], [dict(item, id=1)])
        self.assertFalse(rejected)
        self.assertEqual(accepted[0]["quote"], sentence)

    def test_another_process_and_operation(self):
        result = direct_answer("Does casting always need polishing?",
                               [self.source("Casting sometimes needs polishing.")])
        self.assertEqual(result[1], "Casting sometimes needs polishing.")

    def test_different_scope_or_target_is_left_to_research(self):
        for text in ("SLS may require support removal.", "FDM may require polishing.",
                     "FDM may require support removal training.", "It is false that FDM may require support removal.",
                     "FDM may require support removal only during prototyping."):
            with self.subTest(text=text):
                self.assertIsNone(direct_answer(self.question, [self.source(text)]))

    def test_disagreement_does_not_select_one_side(self):
        sources = [self.source("FDM always requires support removal."), self.source("FDM may need support removal.")]
        self.assertIsNone(direct_answer(self.question, sources))
