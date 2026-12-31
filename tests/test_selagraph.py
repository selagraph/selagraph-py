import json
import os
import tempfile
import unittest

import selagraph

MODEL = (
    'lml "1.0"\n\nprofile m {\n  projection card { target: "html" }\n'
    '  projection data { target: "json" }\n}\n\nmodels M {\n  class Sample {\n'
    '    attribute mass, String { cardinality 1 }\n'
    '    attribute note, String { default: "none" }\n  }\n}\n'
)
MODEL_SOURCE = (
    'use m from "models/m.selm"\n\n~~ Scope\n\ntype: m.sample\nmass: 2.5 µg\n'
)


class SelagraphRuntimeTest(unittest.TestCase):
    def test_the_version_is_the_engine_version(self):
        self.assertRegex(selagraph.version(), r"^\d+\.\d+\.\d+$")

    def test_the_engine_version_matches_the_expected_engine_version(self):
        expected = os.environ.get("SELAGRAPH_ENGINE_VERSION")
        if not expected:
            self.skipTest("SELAGRAPH_ENGINE_VERSION is not set")
        self.assertEqual(selagraph.version(), expected)

    def test_a_null_input_is_refused(self):
        with self.assertRaises(ValueError):
            selagraph.parse(None)
        with self.assertRaises(ValueError):
            selagraph.describe(None)
        with self.assertRaises(ValueError):
            selagraph.install_files(None)
        with self.assertRaises(ValueError):
            selagraph.materialize("~~ Scope\n", None)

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

    def test_test_reports_a_directory_that_is_not_a_suite(self):
        with tempfile.TemporaryDirectory() as directory:
            result = selagraph.test(directory)
        self.assertFalse(result["ok"])
        self.assertIn("error", result)

    def test_test_files_runs_a_suite_given_in_memory(self):
        files = {
            "cases/core-1/probe.yaml": (
                "cases:\n"
                "  - id: core-1/probe/001\n"
                "    clause: core-1#heading\n"
                "    kind: read\n"
                "    input: |\n"
                "      ~~ Scope\n"
                "      type: iso-standard.section.scope\n"
                "    expect:\n"
                "      node: iso-standard.section.scope\n"
                "      title: Scope\n"
            )
        }
        result = selagraph.test_files(files)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["passed"], 1)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["failures"], [])
        rejected = selagraph.test_files("not json")
        self.assertFalse(rejected["ok"])
        self.assertIn("error", rejected)

    def test_installed_files_resolve_model_imports_matrix_describe_and_materialize(self):
        installed = selagraph.install_files({"models/m.selm": MODEL})
        self.assertEqual(installed, {"ok": True, "files": 1})
        try:
            matrix = selagraph.matrix(MODEL_SOURCE)
            self.assertEqual(
                matrix,
                {
                    "ok": True,
                    "matrix": [
                        {
                            "type": "m.sample",
                            "model": "m",
                            "projection": "card",
                            "target": "html",
                        },
                        {
                            "type": "m.sample",
                            "model": "m",
                            "projection": "data",
                            "target": "json",
                        },
                    ],
                },
            )

            description = selagraph.describe("m.sample", MODEL_SOURCE)
            self.assertTrue(description["ok"], description)
            self.assertEqual(description["description"]["class"], "Sample")
            self.assertEqual(description["description"]["slots"], ["mass", "note"])
            self.assertTrue(
                description["description"]["slot-details"]["mass"]["required"]
            )

            materialized = selagraph.materialize(MODEL_SOURCE, "json")
            self.assertTrue(materialized["ok"], materialized)
            instance = materialized["instances"][0]
            self.assertEqual(instance["type"], "m.sample")
            self.assertIn('"note":"none"', instance["text"])
            self.assertEqual(selagraph.materialize(MODEL_SOURCE), materialized)
        finally:
            cleared = selagraph.install_files({})
        self.assertEqual(cleared, {"ok": True, "files": 0})
        missing = selagraph.matrix(MODEL_SOURCE)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["diagnostics"][0]["code"], "SG-IO-001")

    def test_install_files_accepts_json_and_rejects_bad_input(self):
        installed = selagraph.install_files(json.dumps({"models/m.selm": MODEL}))
        self.assertEqual(installed, {"ok": True, "files": 1})
        try:
            self.assertTrue(selagraph.matrix(MODEL_SOURCE)["ok"])
        finally:
            selagraph.install_files({})
        rejected = selagraph.install_files("not json")
        self.assertFalse(rejected["ok"])
        self.assertIn("error", rejected)

    def test_diagnostics_reports_parse_static_and_evaluation_diagnostics(self):
        self.assertEqual(
            selagraph.diagnostics("~~ Scope\ntype: iso-standard.section.scope\n"),
            {"ok": True, "diagnostics": []},
        )
        broken = selagraph.diagnostics("{\ntype: note\n")
        self.assertFalse(broken["ok"])
        self.assertEqual(broken["diagnostics"][0]["code"], "SG-Lex-002")

        static_error = selagraph.diagnostics(
            '~~ Scope\ntype: iso-standard.section.scope\n\nValue: = "a" + 1\n'
        )
        self.assertFalse(static_error["ok"])
        self.assertEqual(static_error["diagnostics"][0]["code"], "SG-Type-001")

        assertion = selagraph.diagnostics(
            "~~ Scope\ntype: iso-standard.section.scope\n\nassert count(sections) == 0\n"
        )
        self.assertFalse(assertion["ok"])
        self.assertEqual(assertion["diagnostics"][0]["code"], "SG-Eval-002")

    def test_a_matrix_of_a_document_without_model_declarations_is_empty(self):
        self.assertEqual(
            selagraph.matrix("~~ Scope\n\nBody.\n"),
            {"ok": True, "matrix": []},
        )

    def test_round_trip_reports_lossless_and_broken_documents(self):
        result = selagraph.round_trip(
            "~~   Scope\ntype:iso-standard.section.scope\n\nBody.\n"
        )
        self.assertEqual(
            result, {"ok": True, "lossless": True, "differences": []}
        )
        failed = selagraph.round_trip("{\ntype: note\n")
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["diagnostics"][0]["code"], "SG-Lex-002")

    def test_describe_and_types_answer_from_the_builtin_vocabulary(self):
        description = selagraph.describe("rice.sample")
        self.assertTrue(description["ok"], description)
        self.assertEqual(description["description"]["class"], "Sample")
        self.assertEqual(
            description["description"]["slots"],
            ["mass", "moisture", "origin", "tags"],
        )
        self.assertEqual(
            selagraph.types(),
            {"ok": True, "types": ["rice.definition", "rice.note", "rice.sample"]},
        )
        self.assertEqual(
            selagraph.types("~~ Scope\ntype: iso-standard.section.scope\n"),
            {"ok": True, "types": ["iso-standard.section.scope"]},
        )

    @unittest.skipUnless(
        os.environ.get("SELAGRAPH_SUITE"), "SELAGRAPH_SUITE is not set"
    )
    def test_the_conformance_suite_passes(self):
        result = selagraph.test(os.environ["SELAGRAPH_SUITE"])
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["failed"], 0)
        self.assertGreater(result["passed"], 0)


if __name__ == "__main__":
    unittest.main()
