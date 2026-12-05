import unittest
from unittest.mock import AsyncMock, patch

from defusedxml.common import EntitiesForbidden

from noesis.comparison import compare
from noesis.full_text import article_sections, deduplicate, enrich, get_article

ARTICLE = b"""<article><body>
<sec><title>Methods</title><p>We compared 40 insulated homes using the same heat pump.</p></sec>
<sec><title>Results</title><p>Electricity use fell by ten percent under the test conditions.</p></sec>
<sec><title>Limitations</title><p>Only one winter was measured, which limits long-term estimates.</p></sec>
</body></article>"""


class AcademicTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_text_comparison_uses_fixed_provider_and_cites_sections(self):
        item = {"title": "Heat pumps", "url": "https://doi.org/10.123/example",
                "text": "We compared heat pumps.", "doi": "10.123/example"}
        sources = deduplicate([item, dict(item, doi="10.123/EXAMPLE", pmcid="PMC123")])
        self.assertEqual(len(sources), 1)
        refs = [{"id": 1, "title": item["title"], "url": item["url"]}]
        with patch("noesis.full_text.fetch", AsyncMock(return_value=ARTICLE)) as fetch:
            self.assertEqual(await enrich(sources, refs), (1, 1))
            fetch.assert_awaited_once_with(
                "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC123/fullTextXML", cap=3_000_000)
            with self.assertRaises(ValueError):
                await get_article("../external")
        row = compare(sources, refs, "How much electricity did the heat pump use?")[0]
        self.assertEqual(row["coverage"], "Full text available")
        self.assertEqual(row["finding_section"], "Results")
        self.assertIn("ten percent", row["finding"])
        self.assertEqual(row["limitation_section"], "Limitations")

    def test_untrusted_xml_entities_are_rejected(self):
        with self.assertRaises(EntitiesForbidden):
            article_sections(b'<!DOCTYPE a [<!ENTITY e "expanded">]><article><body><p>&e;</p></body></article>')
