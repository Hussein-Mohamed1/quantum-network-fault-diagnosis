# QuantumTrace

QuantumTrace accepts a JSON snapshot of four network components and returns every combination of faults consistent with the observations. Qiskit builds a Grover oracle directly from the same observed path rules. The branch-office example reproduces the original result of **3,903 consistent samples in 4,096 shots**, compared with **18.75%** success from uniform guessing. On a different input, three probes uniquely identify two simultaneous faults in a chain.

## Run

From the repository root on Windows with Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe diagnose.py examples/line.json
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m nbconvert --to notebook --execute --inplace QuantumTrace.ipynb
```

The last command reruns all experiments from a fresh kernel and writes plots and measurements to `results/`. Alternatively open [the standalone notebook](QuantumTrace.ipynb) with the project interpreter and choose **Restart Kernel and Run All**. The editable JSON near the end accepts a complete network definition. The notebook embeds its code, schema and examples and needs no external service after dependency installation.

## Try a different network

| Input | What the evidence identifies |
| --- | --- |
| [Branch office](examples/original.json) | A working DNS probe and HTTP timeout admit WAN failure, application failure, or both. |
| [Linear chain](examples/line.json) | The middle pair passes while each endpoint fails a local management check. Both endpoints must be faulty. |
| [Pinned ring](examples/ring.json) | Two known paths connect the same endpoints. Only the west service explains the failed counterclockwise probe. |

Copy any example, change the components, connections, ordered probe paths and readings, then pass the file to `diagnose.py`. An omitted reading is unknown. A passing probe clears every function on its path. A failing probe needs at least one fault on its path. Fault bits represent modeled function failures. The result includes every compatible mask and its component names, including simultaneous faults.

Read `status`, `diagnoses` and `warnings` first. An ambiguous snapshot admits several explanations. An inconsistent snapshot admits none. Sampling frequencies describe the circuit output. Estimating the probability of a real fault would need additional evidence and a probabilistic model. The four data bits and up to three reversible flags fit the seven-qubit primary budget. Further active readings still yield classical results.

## Implementation and evidence

- [Before-and-after report, schema guide, gate walkthrough, benchmarks and limitations](GENERALIZED_IMPLEMENTATION.md)
- [Machine-readable JSON Schema](network.schema.json) and [validated network model](network.py)
- [Classical solvers and oracle](diagnosis.py) and [experiment and result construction](experiments.py)
- [Measured results and resource ledger](results/experiments.json), [interference](results/interference.png), [measurement histogram](results/diagnoses.png), [Grover iteration sweep](results/iterations.png), [noise](results/noise.png) and [scaling](results/scaling.png)
- [Future Packet Tracer adapter contract](PACKET_TRACER_INTEGRATION_REQUIREMENTS.md)

The team reports organizer approval for full AI assistance. Codex implemented and tested the generalized engine, executed the experiments, and prepared the notebook and documentation. The team is responsible for reviewing and disclosing assistance on the submission form.
