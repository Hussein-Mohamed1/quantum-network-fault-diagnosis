import itertools
import json
from pathlib import Path
import unittest
import numpy as np
from qiskit.quantum_info import Statevector
from diagnosis import exhaustive, pruned, oracle, search, predicted, iterations
from network import load_network
from experiments import compile_circuit, sample, success, phase_evidence

PATHS, _ = load_network(Path(__file__).parent / "examples/original.json").constraints()
CASES = {"healthy": (True, True), "WAN ambiguity": (False, True),
         "DNS outage": (True, False), "WAN passes only": (True, None),
         "no telemetry": (None, None)}


class DiagnosisTests(unittest.TestCase):
    def test_topology_examples(self):
        expected = {"WAN ambiguity": [2, 4, 6], "DNS outage": [8], "healthy": [0],
                    "WAN passes only": [0, 8], "no telemetry": list(range(16))}
        for name, solutions in expected.items():
            self.assertEqual(exhaustive(4, PATHS, CASES[name]), solutions)
        self.assertEqual(exhaustive(4, (PATHS[0], PATHS[0]), (False, True)), [])

    def test_all_observations_and_oracle_columns(self):
        for obs in itertools.product((True, False, None), repeat=2):
            valid = exhaustive(4, PATHS, obs)
            self.assertEqual(pruned(4, PATHS, obs)[0], valid)
            mark = oracle(4, PATHS, obs)
            for x in range(16):
                state = Statevector.from_int(x, 2**mark.num_qubits)
                np.testing.assert_allclose(state.evolve(mark).data,
                                           state.data * (-1 if x in valid else 1), atol=1e-10)
            rounds = iterations(4, len(valid))
            state = Statevector.from_instruction(search(4, PATHS, obs, rounds))
            probs = state.probabilities(range(4))
            self.assertAlmostEqual(sum(probs[x] for x in valid), predicted(4, len(valid), rounds))

    def test_conflicting_oracle(self):
        paths = (PATHS[0], PATHS[0])
        obs = (True, False)
        self.assertEqual(pruned(4, paths, obs)[0], [])
        state = Statevector.from_instruction(search(4, paths, obs, 0))
        np.testing.assert_allclose(state.data, state.evolve(oracle(4, paths, obs)).data, atol=1e-10)

    def test_interference_and_sampling(self):
        evidence = phase_evidence(4, PATHS, CASES["WAN ambiguity"])
        self.assertLess(evidence["q0_purity"], 0.99)
        np.testing.assert_allclose(np.abs(evidence["initial"]), np.abs(evidence["marked"]))
        np.testing.assert_allclose(evidence["amplified"], 2*np.mean(evidence["marked"])-np.array(evidence["marked"]))
        for name in ("WAN ambiguity", "DNS outage", "healthy", "WAN passes only"):
            obs = CASES[name]
            valid = exhaustive(4, PATHS, obs)
            r = iterations(4, len(valid))
            counts, _ = sample(compile_circuit(search(4, PATHS, obs, r, True)))
            self.assertGreater(success(counts, valid), len(valid)/16)
            self.assertAlmostEqual(success(counts, valid), predicted(4,len(valid),r), delta=.04)

    def test_edge_cases(self):
        for m in (0, 8, 16):
            self.assertEqual(iterations(4, m), 0)
        with self.assertRaises(ValueError):
            iterations(4, 17)
        for paths, obs in [(((),), (True,)), (((0, 0),), (True,)), (PATHS, (True,)),
                           (((4,),), (True,)), (PATHS, ("yes", False))]:
            with self.assertRaises(ValueError):
                oracle(4, paths, obs)

    def test_submission_uses_tested_sources(self):
        root = Path(__file__).parent
        notebook = json.loads((root / "QuantumTrace.ipynb").read_text(encoding="utf-8"))
        cells = ["".join(cell["source"]).strip() for cell in notebook["cells"] if cell["cell_type"] == "code"]
        model = (root / "diagnosis.py").read_text(encoding="utf-8")
        classical, quantum = model.split("def phase_flip", 1)
        self.assertIn(classical.strip(), cells)
        self.assertIn("def phase_flip" + quantum.rstrip(), cells)
        experiments = (root / "experiments.py").read_text(encoding="utf-8")
        embedded = "\n".join(line for line in experiments.splitlines()
                             if not line.startswith(("from diagnosis import ", "from network import ")))
        self.assertIn(embedded.strip(), cells)
        network = (root / "network.py").read_text(encoding="utf-8")
        embedded = "\n".join(line for line in network.splitlines() if not line.startswith("SCHEMA ="))
        self.assertIn(embedded.strip(), cells)


if __name__ == "__main__":
    unittest.main()

