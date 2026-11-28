"""Reproducible experiment functions. All timings are local elapsed seconds."""
from statistics import median
from time import perf_counter
from importlib.metadata import version
import platform
import numpy as np
from qiskit import transpile
from qiskit.quantum_info import Statevector, partial_trace
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error
from diagnosis import exhaustive, pruned, oracle, search, iterations, predicted
from network import parse_network
from pathlib import Path
import json

SEED = 2711
SHOTS = 4096
BASIS = ["rz", "sx", "x", "cx"]


def compile_circuit(circuit):
    return transpile(circuit, basis_gates=BASIS, optimization_level=1, seed_transpiler=SEED,
                     num_processes=1)


def resources(circuit):
    return {"qubits": circuit.num_qubits, "depth": circuit.depth(), "gates": dict(circuit.count_ops())}


def sample(compiled, error=0.0):
    noise = NoiseModel()
    if error:
        noise.add_all_qubit_quantum_error(depolarizing_error(error, 2), ["cx"])
    backend = AerSimulator(method="density_matrix" if error else "statevector",
                           noise_model=noise if error else None,
                           max_parallel_threads=1)
    start = perf_counter()
    result = backend.run(compiled, shots=SHOTS, seed_simulator=SEED).result()
    counts = dict(result.get_counts())
    return counts, perf_counter() - start


def timing(function, *args):
    times = []
    for _ in range(31):
        start = perf_counter()
        function(*args)
        times.append(perf_counter() - start)
    return median(times)


def success(counts, valid):
    return sum(count for key, count in counts.items() if int(key, 2) in valid) / sum(counts.values())


def benchmark(n, paths, observed):
    valid = exhaustive(n, paths, observed)
    other, nodes, leaves = pruned(n, paths, observed, details=True)
    assert valid == other
    rounds = iterations(n, len(valid))
    oracle_s = timing(oracle, n, paths, observed)
    start = perf_counter()
    circuit = search(n, paths, observed, rounds, measure=True)
    build_s = perf_counter() - start
    start = perf_counter()
    compiled = compile_circuit(circuit)
    compile_s = perf_counter() - start
    counts, seconds = sample(compiled)
    return dict(valid=valid, uniform=len(valid)/2**n, rounds=rounds,
                theory=predicted(n, len(valid), rounds), success=success(counts, valid),
                counts=counts, simulator_s=seconds, compile_s=compile_s,
                exhaustive_s=timing(exhaustive, n, paths, observed),
                pruned_s=timing(pruned, n, paths, observed), nodes=nodes,
                full_checks=2**n, pruned_full_checks=leaves, exhaustive_nodes=2**n,
                oracle_build_s=oracle_s, circuit_build_s=build_s,
                data=n, ancillas=circuit.num_qubits-n,
                logical=resources(circuit), compiled=resources(compiled))


def phase_evidence(n, paths, observed):
    initial = Statevector.from_instruction(search(n, paths, observed, 0))
    marked = initial.evolve(oracle(n, paths, observed))
    amplified = Statevector.from_instruction(search(n, paths, observed, 1))
    reduced = partial_trace(marked, range(1, marked.num_qubits))
    size = 2**n
    return dict(initial=initial.data[:size].real.tolist(), marked=marked.data[:size].real.tolist(),
                amplified=amplified.data[:size].real.tolist(),
                q0_purity=float(np.trace(reduced.data @ reduced.data).real))


def diagnose(network):
    """Produce the JSON-compatible diagnosis and evidence for a validated snapshot."""
    start = perf_counter()
    paths, observed = network.constraints()
    preprocess_s = perf_counter() - start
    n = len(network.components)
    flags = sum(value is not None for value in observed)
    if flags <= 3:
        row = benchmark(n, paths, observed)
        row["quantum_status"] = "sampled"
    else:
        valid = exhaustive(n, paths, observed)
        other, nodes, leaves = pruned(n, paths, observed, details=True)
        assert valid == other
        row = dict(valid=valid, nodes=nodes, pruned_full_checks=leaves, full_checks=2**n,
                   exhaustive_nodes=2**n, pruned_s=timing(pruned, n, paths, observed),
                   exhaustive_s=timing(exhaustive, n, paths, observed), data=n,
                   ancillas=flags, uniform=len(valid)/2**n, counts=None, frequencies=None,
                   success=None, theory=None, rounds=None, logical=None, compiled=None,
                   quantum_status="over_budget", shots=0)
    valid = row["valid"]
    m = len(valid)
    status = "inconsistent" if not m else "unique" if m == 1 else "ambiguous"
    row.update(network_id=network.id, mapping=network.mapping, search_space_size=2**n,
               observations={p.id: p.observation for p in network.probes},
               component_states=dict(network.component_states), preprocess_s=preprocess_s,
               diagnoses=[network.decode(i) for i in valid], valid_count=m, status=status,
               warnings={"unique": [], "ambiguous": ["Several fault configurations fit the observations."],
                         "inconsistent": ["No configuration satisfies all observations."]}[status],
               seed=SEED,
               interpretation="Frequencies measure circuit sampling, not real-world fault likelihood.")
    if flags > 3:
        row["warnings"].append(f"{flags} active constraints require {n + flags} qubits; budget is 7.")
        return row
    keys = [format(i, f"0{n}b") for i in range(2**n)]
    probabilities = Statevector.from_instruction(search(n, paths, observed, row["rounds"])).probabilities(range(n))
    curve = []
    for k in range(6):
        state = Statevector.from_instruction(search(n, paths, observed, k))
        curve.append(dict(rounds=k, exact=float(sum(state.probabilities(range(n))[valid])),
                          theory=predicted(n, m, k)))
    row.update(frequencies={key: row["counts"].get(key, 0)/SHOTS for key in keys},
               exact_probabilities=dict(zip(keys, probabilities.tolist())),
               phase=phase_evidence(n, paths, observed), iteration_curve=curve, shots=SHOTS)
    return row


def run_experiments(examples):
    original = examples["original"]
    cases = {}
    patterns = {"healthy": ("pass", "pass"), "WAN ambiguity": ("fail", "pass"),
                "DNS outage": ("pass", "fail"), "WAN passes only": ("pass", "unknown"),
                "both fail": ("fail", "fail"), "no telemetry": ("unknown", "unknown")}
    for name, values in patterns.items():
        observations = dict(zip([p["id"] for p in original["probes"]], values))
        cases[name] = diagnose(parse_network({**original, "observations": observations}))
    cases["conflicting reports"] = diagnose(parse_network({**original, "component_states": {"dns": "faulty"}}))
    for key, raw in examples.items():
        if key != "original":
            cases[key] = diagnose(parse_network(raw))
    paths, obs = parse_network(original).constraints()
    main = cases["WAN ambiguity"]
    circuit = compile_circuit(search(4, paths, obs, main["rounds"], measure=True))
    noise = []
    for error in [0, 0.001, 0.005, 0.01, 0.03]:
        counts, seconds = sample(circuit, error)
        noise.append(dict(cx_error=error, counts=counts, success=success(counts, main["valid"]),
                          simulator_s=seconds))
    scaling = []
    # Add components in series on the WAN branch. Both probes passing marks only zero.
    for n in range(4, 8):
        extended = (paths[0] + tuple(range(4, n)), paths[1])
        scaling.append(benchmark(n, extended, (True, True)))
    return dict(seed=SEED, shots=SHOTS, basis=BASIS, optimization_level=1,
                python=platform.python_version(), platform=platform.platform(),
                versions={key: version(key) for key in ("qiskit","qiskit-aer","numpy","matplotlib","ipykernel","jupyterlab")},
                cases=cases, phase=main["phase"], noise=noise, scaling=scaling)

