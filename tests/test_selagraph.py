import re
import unittest

import selagraph


class SelagraphRuntimeTest(unittest.TestCase):
    def test_the_version_is_the_engine_version(self):
        self.assertRegex(selagraph.version(), r"^\d+\.\d+\.\d+$")

    def test_a_parse_returns_the_diagnostics_of_r3(self):
        result = selagraph.parse("~~ Scope\ntype: iso-standard.section.scope\n")
        self.assertFalse(result["ok"])
        self.assertEqual(result["diagnostics"][0]["code"], "SG-Parser")


if __name__ == "__main__":
    unittest.main()
