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
        with self.assertRaises(ValueError):
            selagraph.diff(None, "~~ Scope\n")
        with self.assertRaises(ValueError):
            selagraph.diff("~~ Scope\n", None)
        with self.assertRaises(ValueError):
            selagraph.merge(None, "~~ Scope\n", "~~ Scope\n")
        with self.assertRaises(ValueError):
            selagraph.merge("~~ Scope\n", None, "~~ Scope\n")
        with self.assertRaises(ValueError):
            selagraph.merge("~~ Scope\n", "~~ Scope\n", None)
        with self.assertRaises(ValueError):
            selagraph.review(None)
        with self.assertRaises(ValueError):
            selagraph.convert(None, "sel")
        with self.assertRaises(ValueError):
            selagraph.convert("~~ Scope\n", None)
        with self.assertRaises(ValueError):
            selagraph.render(None, "json")
        with self.assertRaises(ValueError):
            selagraph.render("~~ Scope\n", None)
        with self.assertRaises(ValueError):
            selagraph.protect(None)
        with self.assertRaises(ValueError):
            selagraph.verify_chain(None)
        with self.assertRaises(ValueError):
            selagraph.lock(None)
        with self.assertRaises(ValueError):
            selagraph.evaluate(None)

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

    def test_evaluate_applies_inputs_and_limits(self):
        source = "~~ Scope\ntype: iso-standard.section.scope\n\nvalue: = name\n"
        result = selagraph.evaluate(source, {"inputs": {"name": "World"}})
        self.assertTrue(result["ok"], result)
        self.assertIn("World", json.dumps(result["graph"]))
        as_text = selagraph.evaluate(source, json.dumps({"inputs": {"name": "World"}}))
        self.assertTrue(as_text["ok"], as_text)
        self.assertIn("World", json.dumps(as_text["graph"]))
        limited = selagraph.evaluate(
            "~~ Scope\ntype: iso-standard.section.scope\n\n{ count(sections) }\n",
            {"limits": {"steps": 1}},
        )
        self.assertFalse(limited["ok"])
        self.assertEqual(limited["diagnostics"][0]["code"], "SG-Eval-001")
        bad = selagraph.evaluate(source, {"nope": True})
        self.assertFalse(bad["ok"])
        self.assertIn("unknown evaluate option", bad["error"])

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
            {
                "ok": True,
                "types": [
                    "annotation.annotation-section",
                    "annotation.entry",
                    "annotation.hierarchy",
                    "annotation.marker",
                    "annotation.reference",
                    "annotation.registry",
                    "annotation.section",
                    "annotation.text",
                    "annotation.text-block",
                    "cham.annotation",
                    "cham.annotation-section",
                    "cham.book",
                    "cham.frontmatter",
                    "cham.marker",
                    "cham.part",
                    "cham.piece",
                    "cham.reference",
                    "cham.registry",
                    "cham.subordinate",
                    "cham.text-block",
                    "rice.definition",
                    "rice.note",
                    "rice.sample",
                ],
            },
        )
        self.assertEqual(
            selagraph.types("~~ Scope\ntype: iso-standard.section.scope\n"),
            {"ok": True, "types": ["iso-standard.section.scope"]},
        )

    def test_diff_reports_equal_and_changed_graphs(self):
        left = "{\ntype: probe.clause\nid: clause-7\nobligation: recommended\n}\n"
        right = "{\ntype: probe.clause\nid: clause-7\nobligation: normative\n}\n"
        self.assertEqual(
            selagraph.diff(left, left),
            {"ok": True, "equal": True, "diff": []},
        )
        changed = selagraph.diff(left, right)
        self.assertTrue(changed["ok"], changed)
        self.assertFalse(changed["equal"])
        change = changed["diff"][0]
        self.assertEqual(change["kind"], "slot-changed")
        self.assertEqual(change["target"], "document.#clause-7")
        self.assertEqual(change["slot"], "obligation")
        self.assertEqual(change["from"], "recommended")
        self.assertEqual(change["to"], "normative")

        broken = selagraph.diff(left, "{\ntype: note\n")
        self.assertFalse(broken["ok"])
        self.assertEqual(broken["diagnostics"][0]["code"], "SG-Lex-002")
        mismatch = selagraph.diff(
            "document {\ntype: alpha\n}\n", "document {\ntype: beta\n}\n"
        )
        self.assertFalse(mismatch["ok"])
        self.assertEqual(mismatch["diagnostics"][0]["code"], "SG-Diff-004")

    def test_merge_resolves_or_reports_conflicts(self):
        base = "{\ntype: probe.clause\nid: clause-7\nobligation: recommended\n}\n"
        ours = "{\ntype: probe.clause\nid: clause-7\nobligation: normative\n}\n"
        theirs = "{\ntype: probe.clause\nid: clause-7\nobligation: may\n}\n"

        clean = selagraph.merge(base, ours, base)
        self.assertTrue(clean["ok"], clean)
        self.assertEqual(clean["conflicts"], [])
        self.assertIn("normative", clean["text"])
        self.assertEqual(
            clean["document"]["content"][0]["slots"]["obligation"], "normative"
        )

        conflicted = selagraph.merge(base, ours, theirs)
        self.assertFalse(conflicted["ok"])
        self.assertEqual(conflicted["diagnostics"][0]["code"], "SG-Diff-002")
        conflict = conflicted["conflicts"][0]
        self.assertEqual(conflict["id"], "conflict-1")
        self.assertEqual(conflict["target"], "document.#clause-7")
        self.assertEqual(conflict["slot"], "obligation")
        self.assertEqual(conflict["ours"], "normative")
        self.assertEqual(conflict["theirs"], "may")
        self.assertIsNone(conflict["resolution"])

        resolved = selagraph.merge(base, ours, theirs, "theirs")
        self.assertTrue(resolved["ok"], resolved)
        self.assertEqual(resolved["conflicts"][0]["resolution"], "theirs")
        self.assertIn("may", resolved["text"])
        ours_resolved = selagraph.merge(base, ours, theirs, "ours")
        self.assertTrue(ours_resolved["ok"], ours_resolved)
        self.assertEqual(ours_resolved["conflicts"][0]["resolution"], "ours")
        self.assertIn("normative", ours_resolved["text"])
        both = selagraph.merge(base, ours, theirs, "both")
        self.assertTrue(both["ok"], both)
        self.assertEqual(both["conflicts"][0]["resolution"], "both")
        self.assertEqual(
            both["document"]["content"][0]["slots"]["obligation"],
            ["normative", "may"],
        )

        unknown = selagraph.merge(base, ours, theirs, "mine")
        self.assertFalse(unknown["ok"])
        self.assertIn("unknown merge policy", unknown["error"])

    def test_review_lists_annotations_and_validates_state(self):
        source = (
            "review(name: ISO, date: 20170101) {\n"
            "  target: #change-1\n"
            "  state: open\n"
            "  text: A note.\n"
            "}\n"
        )
        result = selagraph.review(source)
        self.assertTrue(result["ok"], result)
        annotation = result["reviews"][0]
        self.assertEqual(annotation["reviewer"], "ISO")
        self.assertEqual(annotation["date"], "20170101")
        self.assertEqual(annotation["target"], "#change-1")
        self.assertEqual(annotation["state"], "open")
        self.assertEqual(annotation["text"], "A note.")
        self.assertNotIn("diff", result)

        invalid = selagraph.review(
            "{\ntype: review\nid: review-1\ntarget: #change-1\nstate: pending\ntext: A note.\n}\n"
        )
        self.assertFalse(invalid["ok"])
        self.assertEqual(invalid["diagnostics"][0]["code"], "SG-Diff-003")
        self.assertEqual(invalid["diagnostics"][0]["value"], "pending")
        self.assertEqual(invalid["reviews"][0]["state"], "pending")

        base = "~~ Scope\ntype: iso-standard.section.scope\n"
        compared = selagraph.review(source, base)
        self.assertTrue(compared["ok"], compared)
        self.assertFalse(compared["equal"])
        self.assertTrue(compared["diff"])

        base_only = selagraph.review(None, base=source)
        self.assertTrue(base_only["ok"], base_only)
        self.assertNotIn("diff", base_only)

    def test_convert_imports_and_projects_surfaces(self):
        imported = selagraph.convert("# Title\n\nBody.\n", "markdown")
        self.assertTrue(imported["ok"], imported)
        self.assertTrue(imported["text"])
        self.assertIsInstance(imported["losses"], list)
        self.assertIsInstance(imported["diagnostics"], list)

        source = "~~ Scope\ntype: iso-standard.section.scope\n\nBody.\n"
        projected = selagraph.convert(source, "sel", "markdown")
        self.assertTrue(projected["ok"], projected)
        self.assertIn("Body", projected["text"])
        defaulted = selagraph.convert(source, "sel")
        self.assertTrue(defaulted["ok"], defaulted)
        self.assertIn("iso-standard.section.scope", defaulted["text"])
        alias = selagraph.convert(source, "sel", "md")
        self.assertTrue(alias["ok"], alias)
        self.assertEqual(alias["text"], projected["text"])

        unknown = selagraph.convert(source, "nope")
        self.assertFalse(unknown["ok"])
        self.assertIn("unknown surface", unknown["error"])
        unsupported = selagraph.convert(source, "sel", "pandoc-json")
        self.assertFalse(unsupported["ok"])
        self.assertEqual(unsupported["diagnostics"][0]["code"], "SG-Unresolved-006")

    def test_render_serves_options_stream_and_source_map(self):
        source = (
            "~~ Code\ntype: iso-standard.section.scope\n\n"
            "{\ntype: code\nsurface: ruby\n\nputs \"Hello\"\n}\n"
        )
        plain = selagraph.render(source, "json")
        self.assertTrue(plain["ok"], plain)
        self.assertIn("iso-standard.section.scope", plain["output"])
        self.assertEqual(plain["losses"], [])

        styled = selagraph.render(source, "html", {"theme": "dark", "highlight": True})
        self.assertTrue(styled["ok"], styled)
        output = styled["output"]
        self.assertIn("<style", output)
        self.assertIn("color-scheme: dark", output)
        self.assertIn("tok-", output)

        streamed = selagraph.render(
            source, "html", {"stream": True, "theme": "dark", "highlight": True}
        )
        self.assertTrue(streamed["ok"], streamed)
        self.assertEqual(streamed["output"], output)
        self.assertTrue(streamed["chunks"])
        self.assertTrue(
            all(isinstance(chunk["event"], str) for chunk in streamed["chunks"])
        )

        mapped = selagraph.render(source, "html", {"source_map": True})
        self.assertTrue(mapped["ok"], mapped)
        self.assertEqual(mapped["source_map"]["target"], "html")
        self.assertTrue(mapped["source_map"]["entries"])

        both = selagraph.render(source, "html", {"stream": True, "source_map": True})
        self.assertFalse(both["ok"])
        self.assertIn("cannot be combined", both["error"])

        option_error = selagraph.render(source, "html", {"nope": True})
        self.assertFalse(option_error["ok"])
        self.assertIn("unknown render option", option_error["error"])
        theme_error = selagraph.render(source, "html", {"theme": "neon"})
        self.assertFalse(theme_error["ok"])
        self.assertIn("unknown theme", theme_error["error"])
        target_error = selagraph.render(source, "htmk")
        self.assertFalse(target_error["ok"])
        self.assertEqual(target_error["diagnostics"][0]["code"], "SG-Unresolved-006")
        as_text = selagraph.render(
            source, "html", json.dumps({"theme": "dark", "highlight": True})
        )
        self.assertTrue(as_text["ok"], as_text)
        self.assertEqual(as_text["output"], output)

        pdf = selagraph.render(source, "pdf")
        self.assertTrue(pdf["ok"], pdf)
        self.assertTrue(pdf["output"].startswith("%PDF-1.4"))

        broken = "{\ntype: note\n"
        english = selagraph.render(broken, "json")
        french = selagraph.render(broken, "json", {"locale": "fr"})
        self.assertEqual(english["diagnostics"][0]["code"], "SG-Lex-002")
        self.assertEqual(french["diagnostics"][0]["code"], "SG-Lex-002")
        self.assertNotEqual(
            english["diagnostics"][0]["message"],
            french["diagnostics"][0]["message"],
        )

    def test_protect_and_verify_chain_use_security_options(self):
        muted = (
            "{\ntype: draft-note\nid: note-1\nsecurity.muted: true\n\n"
            "The note is preserved and produces no output.\n}\n"
        )
        value = selagraph.protect(muted)
        self.assertTrue(value["ok"], value)
        self.assertEqual(value["classifications"]["document"], "public")
        self.assertEqual(value["anchors"], [])
        self.assertEqual(len(value["muted"]), 1)
        self.assertEqual(len(next(iter(value["muted"].values()))), 64)
        self.assertNotIn("preserved", value["output"])

        protected = (
            "security.cert {\n  name: alice\n  sha3-256: \"…\"\n}\n\n"
            "{\ntype: clause\nid: clause-1\nclassification: confidential\n"
            "security.protected {\n  recipients: [alice]\n  algorithm: aes-256-gcm\n}\n\n"
            "The moisture content shall not exceed 15 %.\n}\n"
        )
        options = {
            "holder": "alice",
            "capabilities": {"reader": ["alice"]},
            "keys": {"alice": "correct horse battery staple"},
            "now": "2026-01-01",
        }
        value = selagraph.protect(protected, options)
        self.assertTrue(value["ok"], value)
        self.assertTrue(any(path.endswith("#clause-1") for path in value["protected"]))
        self.assertNotIn("moisture", value["output"])

        missing = selagraph.protect(protected)
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["diagnostics"][0]["code"], "SG-Security-011")

        error = selagraph.protect(muted, {"view": "full"})
        self.assertFalse(error["ok"])
        self.assertIn("unknown protect option", error["error"])

        plain = "~~ Scope\ntype: iso-standard.section.scope\n"
        self.assertEqual(
            selagraph.verify_chain(plain), {"ok": True, "anchors": []}
        )
        self.assertTrue(
            selagraph.verify_chain(plain, json.dumps({"holder": "alice"}))["ok"]
        )

        anchored = (
            "security.cert {\n  name: alice\n"
            "  sha3-256: \"0000000000000000000000000000000000000000000000000000000000000000\"\n}\n\n"
            "{\ntype: clause\nid: clause-1\n\nAnchored clause.\n}\n\n"
            "security.chain-anchor {\n  id: anchor-1\n  parents: []\n  signer: alice\n"
            "  timestamp: 2026-12-27T10:00:00Z\n"
            "  payload-hash: \"sha3-256:0000000000000000000000000000000000000000000000000000000000000000\"\n"
            "  signature: \"ml-dsa:00\"\n}\n"
        )
        failed = selagraph.verify_chain(anchored)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["diagnostics"][0]["code"], "SG-Security-007")

    def test_lock_resolves_model_imports_in_memory(self):
        installed = selagraph.install_files({"models/m.selm": MODEL})
        self.assertEqual(installed, {"ok": True, "files": 1})
        try:
            value = selagraph.lock(MODEL_SOURCE)
            self.assertTrue(value["ok"], value)
            entry = value["entries"]["m"]
            self.assertEqual(entry["version"], "0.0.0")
            self.assertEqual(entry["location"], "models/m.selm")
            self.assertTrue(entry["checksum"].startswith("sha3-256:"))
            self.assertEqual(len(entry["checksum"]), len("sha3-256:") + 64)
            self.assertIn("m:", value["lock"])
            self.assertIn("location: models/m.selm", value["lock"])
            self.assertIn("sha3-256:", value["lock"])

            empty = selagraph.lock(
                "~~ Scope\ntype: iso-standard.section.scope\n"
            )
            self.assertEqual(empty["ok"], True)
            self.assertEqual(empty["entries"], {})
        finally:
            selagraph.install_files({})
        missing = selagraph.lock(MODEL_SOURCE)
        self.assertFalse(missing["ok"])
        self.assertTrue(missing["diagnostics"][0]["code"].startswith("SG-IO-00"))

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
