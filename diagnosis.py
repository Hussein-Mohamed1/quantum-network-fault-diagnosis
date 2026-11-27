"""Model, reference solvers and reversible circuits for two service probes."""
from math import asin, pi, sin, sqrt, floor
from qiskit import QuantumCircuit

NAMES = ("switch", "WAN link", "application", "local DNS")
PATHS = ((0, 1, 2), (0, 3))
# True = probe passed, False = probe failed, None = unavailable.
CASES = {"healthy": (True, True), "WAN ambiguity": (False, True),
         "DNS outage": (True, False), "WAN passes only": (True, None),
         "both fail": (False, False), "no telemetry": (None, None)}


def validate(n, paths, observed):
    if n < 2 or len(paths) != len(observed):
        raise ValueError("Use at least two fault bits and one observation per path")
    for path, value in zip(paths, observed):
        if not path or len(set(path)) != len(path) or any(i not in range(n) for i in path):
            raise ValueError("Each path requires distinct in-range fault indices")
        if value is not None and type(value) is not bool:
            raise ValueError("Observations must be True, False or None")


def exhaustive(n, paths, observed):
    """Evaluate full fault masks in ascending integer order."""
    validate(n, paths, observed)
    return [mask for mask in range(1 << n)
            if all(value is None or value == all(not (mask & (1 << i)) for i in path)
                   for path, value in zip(paths, observed))]


def pruned(n, paths, observed):
    """Walk only feasible prefixes. Return solutions and visited node count."""
    validate(n, paths, observed)
    healthy = {i for path, value in zip(paths, observed) if value is True for i in path}
    failed = [sum(1 << i for i in path) for path, value in zip(paths, observed) if value is False]
    answers = []
    visits = 0

    def visit(i, mask):
        nonlocal visits
        visits += 1
        if any(path < (1 << i) and not path & mask for path in failed):
            return
        if i == n:
            answers.append(mask)
            return
        visit(i + 1, mask)
        if i not in healthy:
            visit(i + 1, mask | (1 << i))

    visit(0, 0)
    return sorted(answers), visits


def phase_flip(circuit, bits):
    """Negate the amplitude when all designated controls are one."""
    if len(bits) == 1:
        circuit.z(bits[0])
    elif len(bits) == 2:
        circuit.cz(*bits)
    else:
        target = bits[-1]
        circuit.h(target)
        circuit.mcx(bits[:-1], target)
        circuit.h(target)


def oracle(n, paths, observed):
    """Compile from paths and symptoms only. Flags start and end in zero."""
    validate(n, paths, observed)
    active = [(list(path), value) for path, value in zip(paths, observed) if value is not None]
    check = QuantumCircuit(n + len(active))
    flags = list(range(n, n + len(active)))
    for (path, passed), flag in zip(active, flags):
        check.x(path)
        check.mcx(path, flag)
        check.x(path)
        if not passed:
            check.x(flag)
    result = check.copy()
    if flags:
        phase_flip(result, flags)
        result.compose(check.inverse(), inplace=True)
    else:
        result.global_phase = pi
    return result


def diffuser(n):
    """Reflection 2|s><s| - I on data qubits only."""
    data = list(range(n))
    circuit = QuantumCircuit(n)
    circuit.h(data)
    circuit.x(data)
    phase_flip(circuit, data)
    circuit.x(data)
    circuit.h(data)
    circuit.global_phase = pi
    return circuit


def iterations(n, m):
    """Nearest first peak, taking the smaller iteration on a tie."""
    if not 0 <= m <= 2**n:
        raise ValueError("Invalid marked count")
    if m == 0 or 2*m >= 2**n:
        return 0
    return floor(pi / (4 * asin(sqrt(m / 2**n))))


def predicted(n, m, rounds):
    return sin((2 * rounds + 1) * asin(sqrt(m / 2**n)))**2


def search(n, paths, observed, rounds, measure=False):
    if rounds < 0:
        raise ValueError("Rounds must be nonnegative")
    mark = oracle(n, paths, observed)
    circuit = QuantumCircuit(mark.num_qubits, n if measure else 0)
    circuit.h(range(n))
    for _ in range(rounds):
        circuit.compose(mark, inplace=True)
        circuit.compose(diffuser(n), qubits=range(n), inplace=True)
    if measure:
        circuit.measure(range(n), range(n))
    return circuit

