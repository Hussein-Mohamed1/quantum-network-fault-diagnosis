# QuantumTrace

Which failures fit an application timeout when local DNS still responds? QuantumTrace checks four binary fault hypotheses against two synthetic service probes. The main circuit uses four data qubits and two reversible probe flags. One Grover round returned a consistent fault mask in 3,903 of 4,096 Aer shots (95.29%). Uniform guessing succeeds with probability 3/16 (18.75%).

## Run the submission

Open [QuantumTrace.ipynb](QuantumTrace.ipynb) and choose **Restart Kernel and Run All**. The notebook embeds the model and experiment code and can run independently of the source modules. It writes its results to a `results` directory relative to the working directory. The judge control near the end accepts a pass, fail or unavailable reading for each probe.

From a fresh Windows checkout with Python 3.12, run these commands in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m jupyterlab
```

Select `.venv\Scripts\python.exe` as the VS Code kernel. To execute and save fresh notebook outputs from the command line, run the following from the repository root. Each run refreshes the figures, JSON and machine-dependent timings.

```powershell
.\.venv\Scripts\jupyter-nbconvert.exe --execute --to notebook --inplace QuantumTrace.ipynb
```

## Read the evidence

- [Simulator counts and resource ledger](results/experiments.json) contains seeds, versions, settings, timings, gate counts, depth, intermediate amplitudes and noise and scaling measurements. The notebook displays the four figures and case summaries.
- [Classical model and circuit](diagnosis.py) defines the path rules, exhaustive solver, pruned search and phase oracle. [Experiments](experiments.py) implements simulation and benchmarking. [Tests](test_diagnosis.py) check exact phase signs and clean flags as well as measured output.
- [Submission form description](submission/description.txt) and [judge rehearsal guide](submission/judges.md) cover the project summary and technical questions.
- The local team copy includes `docs/explaination.md` for a beginner walkthrough. Git ignores the entire docs directory by request. The standalone notebook includes the scientific methods and explanations needed for judging.

The simulator measures agreement with the observations. Several fault sets can agree, and the model gives them equal initial weight. Classical pruning listed all solutions faster on this small instance. Known solution counts calibrate the quantum rounds. Hardware execution would add routing, noise and repeated preparation costs.

