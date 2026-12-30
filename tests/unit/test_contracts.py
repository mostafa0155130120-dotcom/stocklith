"""Local, synthetic unit tests; no database or model processes."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT / "backend/domain"),
    str(ROOT / "backend/ai"),
    str(ROOT / "packaging/windows"),
]

from contracts import canonical_code, parse_amount
from followups import calculation, constraints, stock_totals
from release_files import FILES, MODULES, customer_code


class DomainContracts(unittest.TestCase):
    def test_stock_totals(self):
        self.assertEqual(
            stock_totals([2, None, 0, 5]), dict(matched=4, available=2, unknown=1, units=7)
        )

    def test_arabic_decimal(self):
        self.assertEqual(parse_amount("١٬٢٥٠٫٥٠"), 1250.50)
        self.assertEqual(parse_amount("1,250.50"), 1250.50)

    def test_invalid_amount_is_not_silently_coerced(self):
        for value in ("12,50", "abc", "1.2.3", "-1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_amount(value)

    def test_separator_normalization(self):
        self.assertEqual(canonical_code("3882-3881"), "38823881")
        self.assertEqual(canonical_code("3882  3881"), "38823881")

    def test_structured_constraints(self):
        item = constraints("اقل من 500 ومعاك 2 قطع")
        self.assertEqual(item.minimum, 2)
        self.assertEqual(item.below, 500)

    def test_calculation_is_read_only(self):
        self.assertEqual(calculation("لو الزبون خد 3 بسعر 750"), 2250)


class BuildManifest(unittest.TestCase):
    def test_all_sources_exist_and_destinations_unique(self):
        self.assertEqual(len(FILES), len(set(FILES)))
        for source in MODULES:
            self.assertTrue((ROOT / "backend" / source).is_file(), source)

    def test_built_web_matches_signed_payload(self):
        web = ROOT / "dist/web"
        if not web.exists():
            self.skipTest("build web assets first")
        self.assertEqual(
            {p.relative_to(ROOT / "dist").as_posix() for p in web.rglob("*") if p.is_file()},
            {name for name in FILES if name.startswith("web/")},
        )

    def test_customer_requires_explicit_development_marker(self):
        self.assertEqual(customer_code("DEVELOPMENT = True"), "DEVELOPMENT = False")
        with self.assertRaises(ValueError):
            customer_code("no marker")

    def test_no_private_data_in_code_manifest(self):
        for name in FILES:
            self.assertNotIn(Path(name).suffix, {".key", ".gz", ".xlsx", ".db"})
            self.assertNotIn("private-issuer", name)
