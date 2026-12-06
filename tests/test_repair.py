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

    def test_reference_to_underlying_handout_is_not_a_pdf_page(self):
        src = [{"id":1,"page":"page 2","quote":"Source coverage: pp. 21-22. Gold conducts electricity."}]
        claim = {"claim":"Gold conducts electricity (p. 21).","quote":"Gold conducts electricity.","id":1}
        valid, rejected = verify([claim],src)
        self.assertFalse(valid)
        self.assertIn("page reference",rejected[0]["reason"])

    def test_spelled_out_subject_matches_classification_heading_abbreviation(self):
        pages = [{"label":"page 1","text":"Thermal scanning (TS) is used in workshops."},
                 {"label":"page 2","text":"Classification of TS processes\nActive and passive are its two categories."}]
        sources = list(chunks(dict(id="sample",name="Scanning",pages=pages)))
        stale = dict(sources[0],text="Old intro",score=.99)
        result = hybrid("types of thermal scanning",sources,[stale,sources[0]])
        self.assertEqual(result[0]["page"],"page 2")
        self.assertNotIn("Old intro",[r["quote"] for r in result])

    def test_counted_table_requires_complete_rows(self):
        from noesis.tables import classification
        table = "Two sensor types\nType | Signal\nOptical | Light\nAcoustic | Sound"
        src = [{"id":2,"quote":table}]
        result = classification("What are the types of sensors?",src)
        self.assertIn("Optical, Acoustic",result["claim"])
        self.assertEqual(verify([result],src)[0],[result])
        self.assertIsNone(classification("What is the cost?",src))
        self.assertIsNone(classification("types of sensors",[{"id":2,"quote":table.replace("Two","Three")}]))

    def test_labeled_evaluation_reports_missing_concepts(self):
        from noesis.document_benchmark import score
        result = {"claims":[{"id":1,"quote":"Amber","claim":"Amber"}],
                  "evidence":[{"id":1,"page":"page 2","quote":"Amber and blue"}]}
        metrics = score(result,{"pages":["page 1","page 2"],"concepts":[["amber"],["blue"]]})
        self.assertEqual(metrics["page_recall"],.5)
        self.assertEqual(metrics["concept_coverage"],.5)
        self.assertEqual(metrics["citation_span_accuracy"],1)

    def test_comparison_includes_each_subject_and_preserves_exact_text(self):
        from noesis.tables import definitions
        sources = [dict(title=t,section=t,text="Definition: "+t+" measures "+signal+".\nPrinciple: Details.")
                   for t,signal in [("OLS","light"),("ACS","sound")]]
        self.assertEqual([r["quote"] for r in definitions("Compare OLS and ACS.",sources)],
                         ["OLS measures light.","ACS measures sound."])
        self.assertFalse(definitions("Compare OLS and ABC.",sources))

    def test_generation_retries_invalid_json(self):
        import asyncio
        from json import JSONDecodeError
        from unittest.mock import AsyncMock,patch
        from noesis.engine import workflow
        supported = {"id":1,"quote":"Lemons are yellow.","claim":"Lemons are yellow."}
        writer = AsyncMock(side_effect=[JSONDecodeError("incomplete","{",1),[supported]])
        with patch("noesis.providers.synthesis",writer):
            state = asyncio.run(workflow(lambda _:None).ainvoke(dict(question="What color are lemons?",
                model="test",mode="local",sources=[{"text":"Lemons are yellow.","title":"Notes"}])))
        self.assertEqual(state["claims"],[supported])
        self.assertEqual(state["outcome"],"Answer generated")
        self.assertEqual(writer.await_count,2)

    def test_unrelated_passages_do_not_become_answers(self):
        self.assertEqual(hybrid("turbines",[{"title":"Notes","text":"Lemons are yellow."}],[]),[])
