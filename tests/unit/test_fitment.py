"""Deterministic safety gates without database, model or manufacturer data."""

import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend/domain"), str(ROOT / "backend/ai")]

from catalog_search import Catalogue
from followups import calculation, priced_quantity, requested_quantity, split_exclusions


class Evidence(unittest.TestCase):
    def setUp(self):
        self.catalogue = Catalogue()

    def test_names_and_generation(self):
        self.catalogue.add(dict(id=13, name="كوبلن خارجي ميتسوبيشي لانسر كريستالة 1998"))
        self.catalogue.add(dict(id=14, name="كوبلن داخلي ميتسوبيشي لانسر كريستالة 1998"))
        self.catalogue.add(dict(id=15, name="كوبلن خارجي ميتسوبيشي لانسر بطة 1998"))
        query = self.catalogue.parse("كوبلن برا للانسر الكريستالة ١٩٩٨")
        self.assertTrue(self.catalogue.valid(13, query))
        self.assertFalse(self.catalogue.valid(14, query))
        self.assertFalse(self.catalogue.valid(15, query))
        self.assertEqual(self.catalogue.evidence(13, query), "اسم القطعة")

    def test_declared_fields_contradict_title(self):
        self.catalogue.add(
            dict(id=21, name="فلتر زيت سوزوكي سويفت 2014", model="سيراتو", years="2013 - 2015")
        )
        self.assertIsNone(self.catalogue.evidence(21, self.catalogue.parse("سويفت 2014")))
        query = self.catalogue.parse("سيراتو 2014")
        self.assertIsNone(self.catalogue.evidence(21, query))
        self.catalogue.add(dict(id=22, name="فلتر زيت", model="سيراتو", years="2013 - 2015"))
        self.assertEqual(self.catalogue.evidence(22, query), "حقول العربية")
        self.catalogue.add(dict(id=23, name="فلتر زيت 2018", model="سيراتو", years="2013 - 2015"))
        self.assertIsNone(self.catalogue.evidence(23, query))
        self.assertIsNone(self.catalogue.evidence(21, self.catalogue.parse("سيراتو 2018")))

    def test_year_from_code_is_not_evidence(self):
        self.catalogue.add(dict(id=1, name="فلتر زيت سوزوكي", code="Q-2014"))
        self.assertIsNone(self.catalogue.evidence(1, self.catalogue.parse("سوزوكي 2014")))

    def test_arithmetic_and_comparison_are_distinct(self):
        self.assertEqual(
            calculation("لو اشتري 3 بسعر 7 35", "لو اشترى ٣ بسعر ٧٫٣٥"), Decimal("22.05")
        )
        self.assertIsNone(calculation("لو اشتري 3 بسعر 7 352", "لو اشترى ٣ بسعر ٧٫٣٥٢"))
        self.assertIsNone(priced_quantity("فرق السعر بين الاتنين كام"))
        self.assertEqual(priced_quantity("ثمن التلاته دول"), 3)
        self.assertEqual(requested_quantity("خمس قطع منهم يكفوني"), 5)
        self.assertIsNone(requested_quantity("ثلاث قطع منهم تحت 700"))

    def test_negation(self):
        positive, negative = split_exclusions("بلاش اللي بيركب لانوس هات الافيو")
        self.assertEqual(negative, "لانوس")
        self.assertEqual(self.catalogue.parse(positive)["car"], "افيو")
