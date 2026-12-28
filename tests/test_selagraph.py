import re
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


if __name__ == "__main__":
    unittest.main()
