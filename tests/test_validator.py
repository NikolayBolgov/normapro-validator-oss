import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from validator import load_catalog, main, validate

def row(id="A", vehicle="demo", operation="test", minutes=10, includes=None):
    return dict(id=id, vehicle=vehicle, operation=operation, minutes=minutes,
                includes=[] if includes is None else includes)

def codes(rows):
    return {x["code"] for x in validate(rows)["findings"]}

class Tests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(codes([]), {"EMPTY_CATALOG"})
    def test_conflict_despite_invalid_first(self):
        self.assertIn("CONFLICTING_MINUTES", codes([row(minutes=0), row("B", minutes=5), row("C", minutes=20)]))
    def test_valid(self):
        self.assertTrue(validate([row(includes=["B"]), row("B", operation="other")])["valid"])
    def test_distinct_scopes(self):
        self.assertFalse(codes([row(), row("B", "other")]))
    def test_duplicate_and_conflict(self):
        self.assertEqual(codes([row(), row(" a ", minutes=20)]),
                         {"DUPLICATE_ID", "DUPLICATE_OPERATION", "CONFLICTING_MINUTES"})
    def test_bad_values(self):
        for value in [True, -1, 0, 1.5, None, 10081, "NaN"]:
            with self.subTest(value=value):
                self.assertIn("INVALID_MINUTES", codes([row(minutes=value)]))
    def test_missing(self):
        self.assertEqual(codes([{}]), {"INVALID_ID", "INVALID_VEHICLE", "INVALID_OPERATION", "INVALID_MINUTES"})
    def test_reference(self):
        self.assertEqual(codes([row(includes=["X", "A", "X"])]), {"UNKNOWN_REFERENCE", "SELF_REFERENCE", "DUPLICATE_REFERENCE"})
    def test_scope(self):
        self.assertIn("SCOPE_MISMATCH", codes([row(includes=["B"]), row("B", "other")]))
    def test_ambiguous(self):
        self.assertIn("AMBIGUOUS_REFERENCE", codes([row(includes=["B"]), row("B"), row("b")]))
    def test_cycle(self):
        self.assertIn("INCLUSION_CYCLE", codes([row(includes=["B"]), row("B", operation="other", includes=["A"])]))
    def test_parent_time(self):
        self.assertIn("INCLUDED_TIME_EXCEEDS_PARENT", codes([row(includes=["B"]), row("B", operation="other", minutes=20)]))
    def test_bad_rows(self):
        self.assertEqual(codes([None]), {"INVALID_ROW"})
        self.assertIn("INVALID_INCLUDES", codes([row(includes=[1])]))
    def test_iterative_chain(self):
        rows = [row(str(i), operation=str(i), includes=[str(i+1)] if i < 3000 else []) for i in range(3001)]
        self.assertTrue(validate(rows)["valid"])
    def test_examples(self):
        self.assertTrue(validate(load_catalog("examples/valid.json"))["valid"])
        self.assertFalse(validate(load_catalog("examples/invalid.csv"))["valid"])
    def test_malformed(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, contents in [("bad.json", '[{"id":"x","id":"y"}]'), ("bad.json", '{"x":1}'), ("bad.csv", 'id,vehicle,operation,minutes\nx,y,z')]:
                path = Path(folder, name)
                path.write_text(contents)
                with self.assertRaises(ValueError):
                    load_catalog(path)
    def test_cli_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["examples/valid.json"]), 0)
            self.assertEqual(main(["examples/invalid.csv"]), 1)
            self.assertEqual(main(["missing.json"]), 2)
    def test_report_no_values(self):
        self.assertNotIn("secret-example", str(validate([row("secret-example", minutes=0)])))

if __name__ == "__main__":
    unittest.main()
