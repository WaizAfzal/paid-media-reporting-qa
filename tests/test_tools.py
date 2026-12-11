import csv
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from clean_export import run
from export_data import FIELDS, load_export
from make_report import generate, load_period, percent_change

SAMPLE = Path(__file__).resolve().parents[1] / "sample"
OCT = (date(2026, 10, 1), date(2026, 10, 28))
NOV = (date(2026, 11, 1), date(2026, 11, 28))


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / "report.html"

    def csv(self, name, rows, header=FIELDS):
        path = self.root / name
        with path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        return path

    def row(self, day="2026-11-01", campaign="Autumn", currency="PKR", spend="1,234.50", leads="3"):
        return [day, "Meta", "004", campaign, currency, spend, leads]

    def report(self, **changes):
        args = dict(previous=SAMPLE / "previous.csv", current=SAMPLE / "current.csv",
                    old_window=OCT, new_window=NOV, output=self.out, title="Test <Q&A>",
                    controls=SAMPLE / "controls.csv", demo=True)
        return generate(**(args | changes))

    def test_reference_totals(self):
        html = self.report()
        self.assertIn("32,400.00", html)
        self.assertIn("30,000.00", html)
        self.assertIn("-20.0%", html)
        self.assertIn("+20.0%", html)
        self.assertIn("Test &lt;Q&amp;A&gt;", html)
        self.assertIn("Synthetic portfolio example", html)
        self.assertEqual(html, self.out.read_text(encoding="utf-8"))

    def test_counts_dates_and_weighted_cpl(self):
        groups = load_period(SAMPLE / "current.csv", NOV)
        self.assertEqual((groups["Google Ads"].rows, len(groups["Google Ads"].days)), (28, 28))
        self.assertEqual(groups["Google Ads"].cpl, Decimal(240))

    def test_missing_reference_fails_closed(self):
        control = self.csv("bad.csv", [["previous", "Google Ads", "18000", 60]],
                           ["period", "platform", "spend_pkr", "platform_leads"])
        with self.assertRaisesRegex(ValueError, "controls"):
            self.report(controls=control)
        self.assertFalse(self.out.exists())

    def test_without_reference_disclosed(self):
        self.assertIn("Independent platform totals were not supplied", self.report(controls=None))

    def test_missing_channel_zero_lead_and_gaps(self):
        path = self.csv("one.csv", [self.row(leads="0")])
        html = self.report(current=path, controls=None)
        self.assertIn("Confirm date gaps", html)
        self.assertIn("0 / 28", html)
        self.assertIn("1 / 28", html)
        self.assertIn("—", html)
        self.assertEqual(percent_change(Decimal(0), Decimal(21)), "—")

    def test_overlap_refused(self):
        with self.assertRaisesRegex(ValueError, "nonoverlapping"):
            self.report(new_window=OCT)

    def test_unequal_windows_refused(self):
        with self.assertRaisesRegex(ValueError, "equal-length"):
            self.report(new_window=(NOV[0], date(2026, 11, 27)))

    def test_out_of_window_refused(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            self.report(current=SAMPLE / "previous.csv")

    def test_existing_output_preserved(self):
        self.out.write_text("old", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "new"):
            self.report()
        self.assertEqual(self.out.read_text(encoding="utf-8"), "old")

    def test_demo_cleanup_handoff(self):
        out = self.root / "handoff"
        result = run(SAMPLE / "messy.csv", out)
        self.assertEqual((result["input_records"], result["accepted"], result["quarantined"]), (6, 2, 4))
        self.assertFalse(result["ready_for_reporting"])
        clean, errors = load_export(out / "clean.csv")
        self.assertEqual((len(clean), errors, clean[0].campaign_id), (2, [], "0004"))
        self.assertEqual(clean[0].spend, Decimal("1200.50"))
        with self.assertRaisesRegex(ValueError, "new output"):
            run(SAMPLE / "messy.csv", out)

    def test_invalid_financial_fields(self):
        values = [dict(currency="USD"), dict(spend="25.333"), dict(spend="-1"), dict(leads=""),
                  dict(leads="1.1"), dict(spend="12,05"), dict(spend="NaN")]
        rows = [self.row(day=f"2026-11-{i:02}", **v) for i, v in enumerate(values, 1)]
        clean, issues = load_export(self.csv("invalid.csv", rows))
        self.assertEqual((len(clean), len(issues)), (0, len(values)))

    def test_duplicate_even_with_invalid_sibling(self):
        clean, issues = load_export(self.csv("dupes.csv", [self.row(), self.row(spend="oops")]))
        self.assertEqual(clean, [])
        self.assertTrue(all("duplicate" in reason for _, reason in issues))

    def test_formula_like_label_quarantined(self):
        source = self.csv("unsafe.csv", [self.row(campaign=" =cmd")])
        summary = run(source, self.root / "qa")
        self.assertEqual(summary["quarantined"], 1)
        self.assertNotIn("=cmd", (self.root / "qa" / "exceptions.csv").read_text())

    def test_row_shape_and_header(self):
        _, errors = load_export(self.csv("badrow.csv", [["extra"]]))
        self.assertEqual(len(errors), 1)
        with self.assertRaisesRegex(ValueError, "header"):
            load_export(self.csv("badheader.csv", [], ["Date", "Day", *FIELDS[2:]]))

    def test_header_only_input(self):
        source = self.csv("empty.csv", [])
        self.assertFalse(run(source, self.root / "qa")["ready_for_reporting"])
        with self.assertRaisesRegex(ValueError, "no records"):
            self.report(current=source)

    def test_unresolved_rows_block_report(self):
        with self.assertRaisesRegex(ValueError, "rejected"):
            self.report(current=SAMPLE / "messy.csv")


    def test_malformed_duplicate_quarantines_identifiable_sibling_in_both_orders(self):
        good = self.row()
        for malformed in (good[:-1], good + ["extra"]):
            for rows in ([good, malformed], [malformed, good]):
                with self.subTest(rows=rows):
                    clean, issues = load_export(self.csv("dupes.csv", rows))
                    self.assertEqual(clean, [])
                    self.assertEqual([n for n, _ in issues], [2, 3])
                    self.assertTrue(all("duplicate" in error for _, error in issues))

    def test_short_record_with_unavailable_key_does_not_create_a_false_duplicate(self):
        clean, issues = load_export(self.csv("short.csv", [self.row(), ["2026-11-01", "Meta"]]))
        self.assertEqual((len(clean), len(issues)), (1, 1))
        self.assertIn("column count", issues[0][1])

    def test_mapped_aliases_and_reordered_key_columns(self):
        fields = ["Leads", "Day", "Source", "Campaign ID", "Currency", "Amount Spent", "Campaign Name"]
        rows = [["4", "2026-11-01", " META ", "0004", "pkr", "1,200.50", "Autumn"]]
        result, errors = load_export(self.csv("mapped.csv", rows, fields))
        self.assertEqual(errors, [])
        self.assertEqual(result[0].as_csv(), ["2026-11-01", "Meta Ads", "0004", "Autumn", "PKR", "1200.50", 4])
        result, errors = load_export(self.csv("mapped.csv", rows + [rows[0][:-1]], fields))
        self.assertFalse(result)
        self.assertEqual(len(errors), 2)

    def test_illustrative_native_headers_require_explicit_mapping(self):
        variants = [
            ["Day", "Campaign ID", "Campaign", "Currency code", "Cost", "Conversions"],
            ["Reporting starts", "Reporting ends", "Campaign ID", "Campaign name", "Amount spent (PKR)", "Results", "Result indicator"],
        ]
        for header in variants:
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, "header"):
                load_export(self.csv("unmapped.csv", [], header))

    def test_dates_and_missing_identifiers(self):
        for field, value in [(0, "11/01/2026"), (0, "2026-11-31"), (0, ""), (2, ""), (3, ""), (5, "")]:
            row = self.row()
            row[field] = value
            with self.subTest(field=field, value=value):
                clean, issues = load_export(self.csv("bad.csv", [row]))
                self.assertFalse(clean)
                self.assertEqual(len(issues), 1)

    def test_duplicate_and_incorrect_controls(self):
        with (SAMPLE / "controls.csv").open(newline="") as f:
            all_rows = list(csv.reader(f))
        header, controls = all_rows[0], all_rows[1:]
        wrong = [r.copy() for r in controls]
        wrong[0][-1] = str(int(wrong[0][-1]) + 1)
        for bad in (controls + controls[:1], wrong):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.report(controls=self.csv("bad-controls.csv", bad, header))
            self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
