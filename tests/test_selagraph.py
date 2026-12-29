import os
import unittest

import selagraph


class SelagraphRuntimeTest(unittest.TestCase):
    def test_the_version_is_the_engine_version(self):
        self.assertRegex(selagraph.version(), r"^\d+\.\d+\.\d+$")

    def test_a_valid_document_reads(self):
        result = selagraph.parse("~~ Scope\ntype: iso-standard.section.scope\n")
        self.assertTrue(result["ok"])

    def test_a_parse_returns_the_diagnostics_of_r3(self):
        result = selagraph.parse("{\ntype: note\n")
        self.assertFalse(result["ok"])
        self.assertEqual(result["diagnostics"][0]["code"], "SG-Lex-002")

    def test_parse_json_returns_the_graph(self):
        result = selagraph.parse_json("~~ Scope\ntype: iso-standard.section.scope\n")
        self.assertTrue(result["ok"])
        self.assertEqual(
            result["graph"]["content"][0]["type"], "iso-standard.section.scope"
        )

    def test_check_accepts_a_well_formed_document(self):
        result = selagraph.check("~~ Scope\ntype: iso-standard.section.scope\n")
        self.assertEqual(result, {"ok": True, "diagnostics": []})

    def test_evaluate_returns_the_evaluated_graph(self):
        result = selagraph.evaluate(
            "~~ Scope\ntype: iso-standard.section.scope\n\nThere are { count(sections) } sections.\n"
        )
        self.assertTrue(result["ok"])
        self.assertIn("There are 1 sections.", str(result["graph"]))

    def test_project_returns_the_json_output(self):
        result = selagraph.project("~~ Scope\ntype: iso-standard.section.scope\n", "json")
        self.assertTrue(result["ok"])
        self.assertIn("iso-standard.section.scope", result["output"])

    def test_fmt_returns_the_canonical_text(self):
        result = selagraph.fmt("~~ Scope\ntype: iso-standard.section.scope\n")
        self.assertTrue(result["ok"])
        self.assertIsInstance(result["text"], str)
        self.assertTrue(result["text"])

    @unittest.skipUnless(
        os.environ.get("SELAGRAPH_SUITE"), "SELAGRAPH_SUITE is not set"
    )
    def test_the_conformance_suite_passes(self):
        result = selagraph.test(os.environ["SELAGRAPH_SUITE"])
        self.assertTrue(result["ok"])
        self.assertEqual(result["failed"], 0)
        self.assertGreater(result["passed"], 0)


if __name__ == "__main__":
    unittest.main()
