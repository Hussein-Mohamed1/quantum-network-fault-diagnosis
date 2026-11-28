"""Integration checks against independently evaluated JSON path evidence."""
import itertools
import json
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np
from qiskit.quantum_info import Statevector

from diagnosis import exhaustive, oracle, predicted, pruned
from experiments import diagnose
from network import parse_json, parse_network


EXAMPLES = {p.stem: json.loads(p.read_text()) for p in
            (Path(__file__).parent / "examples").glob("*.json")}


class NetworkTests(unittest.TestCase):
    def test_malformed_snapshots(self):
        original = EXAMPLES["original"]
        def changed(field, value):
            return {**original, field: value}
        probe = original["probes"][0]
        for field, value in [
            ("components", original["components"][:3]),
            ("components", [original["components"][0]] * 4),
            ("monitors", original["components"][:1]),
            ("connections", [["sw", "missing"]]),
            ("connections", [["sw", "wan"], ["wan", "sw"]]),
            ("probes", [probe, probe]), ("observations", {"web": None}),
            ("observations", {"absent": "pass"}), ("component_states", {"monitor": "faulty"}),
            ("ground_truth", ["sw"]), ("version", 2), ("metadata", []),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                parse_network(changed(field, value))
        for update in [{"path": []}, {"path": ["sw", "sw"]}, {"path": ["sw", "app"]},
                       {"path": ["monitor", "app"]}, {"path": ["x"]},
                       {"destination": "wan"}, {"source": "absent"}]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                parse_network({**original, "probes": [{**probe, **update}], "observations": {}})
        for text in ['{"id":1,"id":2}', '{"x": NaN}', '{']:
            with self.assertRaises(ValueError):
                parse_json(text)

    def test_order_renaming_metadata_and_encoding(self):
        raw = deepcopy(EXAMPLES["line"])
        raw["components"].reverse()
        raw["components"][0]["id"] = "new-server"
        raw["components"][0]["name"] = "Different name"
        raw = json.loads(json.dumps(raw).replace('"origin"', '"new-server"'))
        raw["metadata"] = {"injected_faults": ["proxy"]}
        network = parse_network(raw)
        self.assertEqual(network.mapping["new-server"], 0)
        for x in range(16):
            self.assertEqual(network.encode(network.decode(x)["ids"]), x)
        self.assertEqual(exhaustive(4, *network.constraints()), [network.encode(["new-server", "edge"])])
        self.assertIn("Different name", network.decode(9)["names"])
        for x in [-1, 16, True]:
            with self.assertRaises(ValueError):
                network.decode(x)
        with self.assertRaises(ValueError):
            network.encode(["unmodeled"])

    def test_all_basis_columns_across_topologies(self):
        for raw in EXAMPLES.values():
            probes = raw["probes"]
            for outcomes in itertools.product(("pass", "fail", "unknown"), repeat=len(probes)):
                readings = dict(zip([p["id"] for p in probes], outcomes))
                network = parse_network({**raw, "observations": readings})
                paths, obs = network.constraints()
                mark = oracle(4, paths, obs)
                expected = []
                for mask in range(16):
                    faulty = set(network.decode(mask)["ids"])
                    fits = all(value == "unknown" or (value == "pass") == faulty.isdisjoint(p["path"])
                               for value, p in zip(outcomes, probes))
                    if fits:
                        expected.append(mask)
                    with self.subTest(network=network.id, outcomes=outcomes, mask=mask):
                        state = Statevector.from_int(mask, 2**mark.num_qubits)
                        np.testing.assert_allclose(state.evolve(mark).data, state.data * (-1 if fits else 1),
                                                   atol=1e-10)
                self.assertEqual(exhaustive(4, paths, obs), expected)
                self.assertEqual(pruned(4, paths, obs)[0], expected)

    def test_diagnosis_results(self):
        original = EXAMPLES["original"]
        cases = [(EXAMPLES["line"], [9]), (EXAMPLES["ring"], [8]), (original, [2, 4, 6]),
                 ({**original, "observations": {}}, list(range(16))),
                 ({**original, "component_states": {"dns": "faulty"}}, []),
                 ({**original, "component_states": {"app": "healthy"}}, [2])]
        for raw, expected in cases:
            net = parse_network(raw)
            row = diagnose(net)
            self.assertEqual(row["valid"], expected)
            self.assertEqual(sum(row["counts"].values()), row["shots"])
            self.assertAlmostEqual(sum(row["frequencies"].values()), 1)
            self.assertEqual(row["valid_count"], len(expected))
            self.assertLessEqual(row["logical"]["qubits"], 7)
            self.assertAlmostEqual(row["theory"], row["success"], delta=.04)
            self.assertAlmostEqual(sum(row["exact_probabilities"][format(x, "04b")] for x in expected),
                                   row["theory"])
            for point in row["iteration_curve"]:
                self.assertAlmostEqual(point["exact"], predicted(4, len(expected), point["rounds"]))
            self.assertLessEqual(row["pruned_full_checks"], row["nodes"])
            self.assertLessEqual(row["pruned_full_checks"], 16)
            self.assertEqual(row["status"], "inconsistent" if not expected else
                             "unique" if len(expected) == 1 else "ambiguous")

    def test_budget_and_missing_observations(self):
        raw = {**EXAMPLES["line"], "component_states": {"edge": "faulty"}}
        net = parse_network(raw)
        with self.assertRaisesRegex(ValueError, "8 qubits"):
            oracle(4, *net.constraints())
        row = diagnose(net)
        self.assertEqual(row["valid"], [9])
        self.assertIsNone(row["counts"])
        self.assertEqual(row["quantum_status"], "over_budget")
        raw.pop("observations")
        raw["component_states"] = {"edge": "unknown"}
        net = parse_network(raw)
        self.assertTrue(all(p.observation == "unknown" for p in net.probes))
        self.assertEqual(oracle(4, *net.constraints()).num_qubits, 4)

    def test_independent_states_and_changed_route(self):
        raw = EXAMPLES["ring"]
        for state, expected in [("healthy", []), ("faulty", [8])]:
            net = parse_network({**raw, "component_states": {"west": state}})
            mark = oracle(4, *net.constraints())
            for mask in range(16):
                basis = Statevector.from_int(mask, 2**mark.num_qubits)
                np.testing.assert_allclose(basis.evolve(mark).data,
                                           basis.data * (-1 if mask in expected else 1), atol=1e-10)
        changed = deepcopy(raw)
        changed["probes"][1]["path"] = changed["probes"][0]["path"]
        before = parse_network(raw).constraints()
        after = parse_network(changed).constraints()
        self.assertNotEqual(oracle(4, *before), oracle(4, *after))
        self.assertEqual(exhaustive(4, *after), [])
