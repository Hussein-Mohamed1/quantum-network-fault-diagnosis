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
from diagnosis import CASES, PATHS, exhaustive, pruned, oracle, search, iterations, predicted

SEED = 2711
SHOTS = 4096
BASIS = ["rz", "sx", "x", "cx"]


def compile_circuit(circuit):
    return transpile(circuit, basis_gates=BASIS, optimization_level=1, seed_transpiler=SEED)


def resources(circuit):
    return {"qubits": circuit.num_qubits, "depth": circuit.depth(), "gates": dict(circuit.count_ops())}


def sample(compiled, error=0.0):
    noise = NoiseModel()
    if error:
        noise.add_all_qubit_quantum_error(depolarizing_error(error, 2), ["cx"])
    backend = AerSimulator(method="density_matrix", noise_model=noise if error else None,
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
    other, nodes = pruned(n, paths, observed)
    assert valid == other
    rounds = iterations(n, len(valid))
    circuit = search(n, paths, observed, rounds, measure=True)
    start = perf_counter()
    compiled = compile_circuit(circuit)
    compile_s = perf_counter() - start
    counts, seconds = sample(compiled)
    return dict(valid=valid, uniform=len(valid)/2**n, rounds=rounds,
                theory=predicted(n, len(valid), rounds), success=success(counts, valid),
                counts=counts, simulator_s=seconds, compile_s=compile_s,
                exhaustive_s=timing(exhaustive, n, paths, observed),
                pruned_s=timing(pruned, n, paths, observed), nodes=nodes,
                full_checks=2**n, data=n, ancillas=circuit.num_qubits-n,
                logical=resources(circuit), compiled=resources(compiled))


def phase_evidence(observed):
    n = 4
    initial = Statevector.from_instruction(search(n, PATHS, observed, 0))
    marked = initial.evolve(oracle(n, PATHS, observed))
    amplified = Statevector.from_instruction(search(n, PATHS, observed, 1))
    reduced = partial_trace(marked, range(1, marked.num_qubits))
    return dict(initial=initial.data[:16].real.tolist(), marked=marked.data[:16].real.tolist(),
                amplified=amplified.data[:16].real.tolist(),
                switch_purity=float(np.trace(reduced.data @ reduced.data).real))


def run_experiments():
    cases = {name: benchmark(4, PATHS, obs) for name, obs in CASES.items()}
    # A contradictory duplicate observation is a sensor consistency test.
    cases["conflicting reports"] = benchmark(4, (PATHS[0], PATHS[0]), (True, False))
    obs = CASES["WAN ambiguity"]
    main = cases["WAN ambiguity"]
    circuit = compile_circuit(search(4, PATHS, obs, main["rounds"], measure=True))
    noise = []
    for error in [0, 0.001, 0.005, 0.01, 0.03]:
        counts, seconds = sample(circuit, error)
        noise.append(dict(cx_error=error, counts=counts, success=success(counts, main["valid"]),
                          simulator_s=seconds))
    scaling = []
    # Add components in series on the WAN branch. Both probes passing marks only zero.
    for n in range(4, 8):
        paths = (tuple([0, 1, 2] + list(range(4, n))), PATHS[1])
        scaling.append(benchmark(n, paths, (True, True)))
    return dict(seed=SEED, shots=SHOTS, basis=BASIS, optimization_level=1,
                python=platform.python_version(), platform=platform.platform(),
                versions={key: version(key) for key in ("qiskit","qiskit-aer","numpy","matplotlib","ipykernel","jupyterlab")},
                cases=cases, phase=phase_evidence(obs), noise=noise, scaling=scaling)

