import unittest
from unittest.mock import AsyncMock, patch

from noesis import providers, review
from noesis.engine import workflow


class VerificationTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_retry_preserves_source_and_allows_abstention(self):
        evidence = [{"id":7, "quote":"Le capteur mesure la vitesse du vent."}]
        retry = [{"code":"empty_answer"}]
        for number in (1, 0, 99, True):
            reply = {"source":number, "answer_text":"The sensor measures wind speed."}
            with patch("noesis.providers.chat", AsyncMock(return_value=reply)):
                claims = await providers.synthesis("What is measured?", evidence, "local", revision=retry)
            if type(number) is int and number == 1:
                self.assertEqual(claims, [{**evidence[0], "claim":reply["answer_text"]}])
            else:
                self.assertEqual(claims, [])

    def test_scoped_benefits_and_absolute_claims(self):
        clause = "The cartridge is inexpensive in some systems."
        self.assertTrue(review.qualification_conflict("The cartridge is inexpensive.", [clause]))
        self.assertFalse(review.qualification_conflict("The cartridge may be inexpensive.", [clause]))
        support = "The surrounding powder can support many overhangs."
        self.assertTrue(review.qualification_conflict("There is no need for supports.", [support]))
        self.assertFalse(review.qualification_conflict("Loose powder can support many overhangs.", [support]))
        self.assertFalse(review.qualification_conflict("No liquid resin is required.", [support]))

    async def test_optional_requirement_keeps_subject_condition_and_source_span(self):
        source = "FDM may require support\nremoval, while SLS requires cooling."
        claim = {"id":1,"claim":"FDM requires support removal.","quote":"support\nremoval"}
        with patch("noesis.review.ask",AsyncMock(return_value={"verdict":"supported"})):
            result = await review.supported("local",[claim],[{"id":1,"quote":source}])
        self.assertEqual(result[0]["claim"],"FDM may require support removal.")
        self.assertIn(result[0]["quote"],source)
        for allowed in ("FDM may require support removal.","FDM requires support removal if supports were used.",
                        "FDM uses filament. SLS requires cooling."):
            self.assertFalse(review.requirement_conflict(allowed,source))
        self.assertTrue(review.requirement_conflict("ABC needs calibration.","ABC may need calibration."))

    async def test_omitted_condition_outside_short_quote_reaches_writer(self):
        quote = "inexpensive sheet stock"
        claim = {"id":1,"claim":"The process uses inexpensive sheet stock.","quote":quote}
        evidence = [{"id":1,"quote":quote+" in some systems."}]
        feedback = []
        with patch("noesis.review.ask", AsyncMock(return_value={"verdict":"supported"})):
            accepted = await review.supported("local",[claim],evidence,feedback)
            self.assertNotIn(claim,accepted)
            self.assertIn("in some systems",accepted[0]["claim"])
            self.assertIn("in some systems",accepted[0]["quote"])
        self.assertIn("in some systems",feedback[0]["reason"])

    async def test_optional_extension_cannot_make_a_complete_list_partial(self):
        responses = [{"verdict":"incomplete","missing":"Applications of the modes."},
                     {"decision":"answer_satisfies_question"}]
        with patch("noesis.review.ask",AsyncMock(side_effect=responses)):
            grade = await review.coverage("local","Name both modes.",[{"claim":"The modes are active and passive."}])
        self.assertEqual(grade["verdict"],"complete")

    async def test_both_requested_sides_need_an_answer_span(self):
        with patch("noesis.review.ask",AsyncMock(return_value={"benefit":"low cost","drawback":"fragile"})):
            grade = await review.coverage("local","List benefits and drawbacks.",[{"claim":"It has low cost."}])
        self.assertEqual(grade["verdict"],"incomplete")
        self.assertIn("drawback",grade["missing"])

    async def test_empty_revision_retains_verified_draft_and_its_grade(self):
        fact = {"id":1,"claim":"Copper conducts electricity.","quote":"Copper conducts electricity."}
        proposed = [fact, dict(fact,id=9,claim="An extra unverified detail.")]
        source = dict(title="Notes",text=fact["quote"],document="doc",page="page 1")
        with patch("noesis.providers.synthesis",AsyncMock(side_effect=[proposed,[]])), \
             patch("noesis.review.plan",AsyncMock(return_value={"search":"copper"})), \
             patch("noesis.review.coverage",AsyncMock(return_value={"verdict":"complete","missing":""})):
            result = await workflow(lambda _:None).ainvoke(dict(question="What conducts electricity?",
                mode="local",sources=[source],model="test"))
        self.assertEqual(result["outcome"],"Answer generated")
        self.assertEqual(result["claims"],[fact])
        self.assertFalse(result["gaps"])
