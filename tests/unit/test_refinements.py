import sys, unittest
from pathlib import Path

base = Path(__file__).resolve().parents[2] / "backend"
sys.path[:0] = [str(base / name) for name in ("inventory", "domain", "ai")]
from followups import priced_quantity, available_only
from catalog_search import Catalogue, normal
from classification import classify


class ShopLanguage(unittest.TestCase):
    def test_price_intent(self):
        for q, n in [
            ("محتاج تلاتة منها هيتكلفوا كام؟", 3),
            ("السبعة دول حسابهم كام", 7),
            ("عايز اتنين من دول بكم", 2),
            ("بكام ٣ من نفس القطعة", 3),
            ("أربعة منه هيبقى الإجمالي كام", 4),
        ]:
            self.assertEqual(priced_quantity(normal(q)), n, q)

    def test_exclude_out_of_stock(self):
        for q in [
            "من غير اللي خلص",
            "شيل اللي مش موجود",
            "سيب اللي خلصان",
            "خلينا في الموجود بس",
            "ماتجيبليش اللي نفد",
        ]:
            self.assertTrue(available_only(normal(q)), q)

    def test_direction(self):
        self.assertEqual(Catalogue().parse("والخلفية؟"), {"end": "خلفي"})

    def test_specific_classification(self):
        for name, expected in [
            ("ماستر دبرياج نيسان", "الدبرياج"),
            ("دبرياج ماستر نيسان", "الدبرياج"),
            ("بلف ترموستات", "التبريد"),
            ("ماستر", "غير مصنف"),
        ]:
            x = {"name": name}
            classify(x)
            self.assertEqual(x["cat"], expected)
