import unittest

from noesis.citations import verify
from noesis.retrieval import chunks, hybrid


class RepairTests(unittest.TestCase):
    def test_toc_points_to_section_and_heading_survives_wrapping(self):
        pages = [{"label":"page 1","text":"Handbook\nTable of contents\n1. Sensor classification\n3"},
                 {"label":"page 2","text":"Handbook\nIntroduction\nSensors are used in the workshop."},
                 {"label":"page 3","text":"Handbook\nSensor classification\nThe two sensor groups are optical and acoustic."}]
        sources = list(chunks(dict(id="sample",name="Field manual",pages=pages)))
        hits = [dict(sources[1],score=.9)]
        result = hybrid("What types of sensors are there?",sources,hits)
        self.assertEqual(result[0]["page"],"page 3")
        self.assertIn(result[0]["quote"],pages[2]["text"])
        self.assertIn("Sensor classification",sources[-1]["navigation"])

    def test_multi_source_quotes_resolve_to_original_text(self):
        sources = [{"id":1,"quote":"The ﬁrst\n group is amber."},{"id":2,"quote":"The second group is blue."}]
        statement = {"claim":"The groups are amber and blue.","id":1,"quote":"first group is amber",
                     "also":[{"id":2,"quote":"second group is blue"}]}
        valid,errors = verify([statement],sources)
        self.assertFalse(errors)
        self.assertEqual(valid[0]["quote"],"ﬁrst\n group is amber")
        for defect,reason in [({"id":7},"incorrect source ID"),({"quote":"red group"},"quotation mismatch")]:
            self.assertEqual(verify([dict(statement,**defect)],sources)[1][0]["reason"],reason)

    def test_unrelated_passages_do_not_become_answers(self):
        self.assertEqual(hybrid("turbines",[{"title":"Notes","text":"Lemons are yellow."}],[]),[])
