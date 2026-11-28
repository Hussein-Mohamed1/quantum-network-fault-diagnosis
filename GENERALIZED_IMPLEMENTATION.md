# Generalized QuantumTrace implementation

## Before and after

Baseline commit `4e257f4` models an access switch, WAN link, application and DNS service. The original low-level functions already accepted paths as index tuples. Its notebook, experiment runner, case definitions and output interpretation used one topology. The new JSON boundary validates a snapshot, then translates its IDs into those same indexed path predicates. The original enumeration, backtracking, phase marking, diffuser and noise/scaling experiments remain the foundation. The original branch office is now an example file.

## Write a network file

Start with [the chain](examples/line.json). Give each modeled function a stable ID and display name, then list the functions in your preferred qubit order. Describe adjacency and record the path that each probe actually requires. Use an observed pass or fail only when the measurement is available. Run `python diagnose.py your-network.json`. The complete structural contract is [network.schema.json](network.schema.json). The parser also checks relationships that JSON Schema cannot express.

| Field | Meaning |
| --- | --- |
| version, id, name | Integer 1, stable network ID and human-readable network name |
| components | Exactly four objects with nonblank id, name and type. IDs are case-sensitive. Types and probe protocols are free text. |
| monitors | Optional trusted endpoint objects with the same fields, sharing the component ID namespace. They have no fault bit. |
| connections | Undirected pairs of declared endpoint IDs. No self-edges or repeated edges. A faultable link or service is itself a component in this dependency graph. |
| probes | Array with unique probe IDs. Each entry has id, type, source, destination and a nonempty ordered path of distinct faultable IDs. |
| observations | Optional object keyed by probe ID. Values are pass, fail or unknown. An absent entry means unknown. |
| component_states | Optional object keyed by faultable ID. Values are healthy, faulty or unknown, based on independent measurement. |
| metadata | Optional object for provenance, timestamps or adapter versions. The parser excludes its contents from diagnostic evidence. |

A faultable endpoint must occupy its end of the path. A trusted endpoint attaches by a declared edge to its nearest path component. Each consecutive pair must be adjacent. A local probe of one function can use the same faultable ID for both endpoints and a singleton path. Empty probe lists are valid. The parser rejects duplicate JSON keys, unknown fields, invalid references and malformed paths. Separate probe IDs may report different observations of the same path. An impossible intersection of **valid** readings is a diagnostic result.

## From symptoms to a mask

The component at position i owns qubit i and bit weight 2^i. Qiskit displays the highest index on the left. Mask 9 is 1001, so positions zero and three are faulty. The Network object provides reversible ID/mask conversion and emits named diagnoses. The empty list of faulty IDs denotes the all-healthy candidate.

For each mask x, a probe passes exactly when its path bitmask AND x equals zero. Each pass forces every path component healthy. Each failure requires at least one path component faulty. Unknown values contribute no rule. Independent healthy/faulty readings compile to singleton passing/failing paths. All active rules must hold. This gives the reference set of compatible masks. Several explanations can be equally compatible even when they have different numbers of faults.

Exhaustive search tests every complete mask. Backtracking tries healthy first and suppresses faulty branches for forced-healthy bits. It rejects a prefix when a failed path has all of its bits assigned healthy. Every recursive invocation counts as one node, including a rejected prefix. Every invocation at the final bit depth counts as one full check, including rejected leaves. The exhaustive solver visits only complete masks. Both output sorted mask integers. The enumeration supplies M for scheduling and the reference set for scoring. An injected fault is experimenter knowledge and must stay outside the evidence.

## What the circuit does

1. Apply H to each data qubit. Every mask starts with amplitude +1/4 and probability 1/16.
2. Allocate one zero flag per active rule. Apply X on its path bits, then a controlled X on the flag. A one-control X is CX, two controls give CCX (Toffoli), and larger paths use MCX. The controls are all one exactly when the original path was healthy. Undo the path X gates. For a failure reading, X on the flag exchanges agreement and disagreement.
3. Mark joint agreement. Z negates the amplitude of a single satisfied flag. CZ performs the corresponding operation for two flags. For three flags H–MCX–H on the last target implements the jointly controlled phase. Applying the inverse flag circuit returns every flag to zero while retaining the sign on each marked mask. With no flags all masks are valid and the oracle adds a global phase of π.
4. Diffuse on data alone. H maps between the computational and uniform bases. X exchanges zero and one, allowing the all-ones phase gate to mark the all-zero basis vector in the transformed basis. Reverse X and H and include the global phase for the exact reflection. Each signed amplitude a becomes twice the mean amplitude minus a.
5. Repeat the scheduled number of rounds, then measure only the four data qubits. For N masks and M solutions, θ = asin(sqrt(M/N)) and ideal success after r rounds is sin²((2r+1)θ). Choose the integer nearest the first peak. Zero rounds handles M=0 or M≥N/2. At M=0 every sample fails verification. At M=N every sample passes. More iterations can overshoot.

For the original ambiguity, marking changes three amplitudes from +1/4 to −1/4. The mean becomes 5/32. Diffusion sends those three to +9/16 and the other thirteen to +1/16. Their squared amplitudes sum to a valid probability of 243/256. The pure post-marking state has first-qubit reduced purity Tr(ρ²)=0.53125, certifying entanglement between the switch and the rest. The notebook records this same cut for each case. Zero or universal marking can leave the uniform product state separable.

The transpiler targets all-to-all RZ, SX, X and CX. RZ rotates phase about Z, SX is a square root of X, and CX flips a target conditional on a control. Compositions of these gates implement the logical operations. Logical multi-control gates can require many elementary operations.

## Verified experiments

Each row uses 4,096 shots and seed 2711. Depth includes measurement after optimization level 1. The two chain endpoint probes exercise separate local management functions. In the ring, packets are pinned to the path specified for each direction around the cycle.

| Snapshot | Consistent masks | Uniform | Rounds | Ideal success | Measured valid shots | Total qubits | Compiled depth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original, both pass | 1 | 6.25% | 3 | 96.13% | 3948 | 6 | 306 |
| Original, web fails, DNS passes | 3 | 18.75% | 1 | 94.92% | 3903 | 6 | 106 |
| Original, web passes, DNS fails | 1 | 6.25% | 3 | 96.13% | 3928 | 6 | 306 |
| Original, only web pass known | 2 | 12.50% | 2 | 94.53% | 3883 | 5 | 168 |
| Original, both fail | 11 | 68.75% | 0 | 68.75% | 2828 | 6 | 4 |
| Original, all unknown | 16 | 100% | 0 | 100% | 4096 | 4 | 4 |
| Original, DNS passes but independently reported faulty | 0 | 0% | 0 | 0% | 0 | 7 | 4 |
| Chain, endpoint failures and passing middle pair | 1 | 6.25% | 3 | 96.13% | 3923 | 7 | 192 |
| Ring, clockwise pass and counterclockwise fail | 1 | 6.25% | 3 | 96.13% | 3928 | 6 | 403 |

The original passing DNS probe clears the switch and DNS. Link alone, application alone or both explain the web timeout. When both probes pass they jointly cover all four functions. When both fail, any faulty switch explains both readings, and some masks with a healthy switch fit as well. With the web pass alone DNS can take either state. In the chain, the middle pass clears filter and proxy. Each singleton failure then forces its endpoint faulty. In the ring, the passing route clears north, east and south. The west service is the only remaining explanation for failure on the other route.

## Reading the result and costs

[The machine-readable experiment ledger](results/experiments.json) contains one diagnosis result per case. The CLI emits the same record for one input. The status reports unique, ambiguous or inconsistent. The mapping and named diagnoses interpret integer masks and measured bitstrings. Counts are sparse. Frequencies and exact probabilities cover every mask in bitstring order. A frequency describes the prepared circuit's output. Estimating real-world fault probabilities would require a fault prior and a telemetry error model.

| Result fields | Unit or interpretation |
| --- | --- |
| search_space_size, valid_count, valid, diagnoses | Number of candidates, number matching, integer masks, named masks |
| full_checks, exhaustive_nodes, nodes, pruned_full_checks | Complete exhaustive evaluations, exhaustive visits, backtracking visits including partial nodes, backtracking leaf evaluations |
| uniform, theory, success | Probability of any matching mask under a uniform draw, ideal Grover schedule and sampled circuit |
| rounds, data, ancillas, logical, compiled | Oracle calls per shot, data and flag counts, logical and basis gate counts and depth |
| preprocess_s, exhaustive_s, pruned_s | Path translation time and median of 31 solver calls including their validation |
| oracle_build_s, circuit_build_s, compile_s, simulator_s | Median standalone oracle construction, full logical build including its oracle, transpilation, then shot execution and retrieval, in seconds. Construction timings overlap. |
| phase, iteration_curve | Signed amplitudes in integer-mask order before/after marking and one diffusion, q0 purity after marking, exact and theoretical success for rounds 0–5 |

For WAN ambiguity the exhaustive solver checked 16 masks. Backtracking visited 11 nodes including 3 full masks. The logical circuit had depth 20. Compilation produced 53 CX, 89 RZ and 20 SX gates plus four measurements, at depth 106. The shot run took about 10.5 ms and compilation 5.8 ms on the verification host. Classical median times were about 35 µs exhaustive and 22 µs pruned. A simulator run samples candidates while classical search enumerates the entire set.

The noise sweep applies two-qubit depolarization after each CX using Aer density-matrix simulation. Ideal runs use statevectors. At CX error strengths 0, 0.001, 0.005, 0.01 and 0.03, measured success was 95.29%, 91.58%, 79.49%, 66.55% and 38.33%. Real devices also have routing, readout and calibration effects.

The scaling experiment alone extends the WAN path to 4–7 data bits with two flags and one all-healthy solution. Compiled depths were 306, 725, 1533 and 2613, with 163, 290, 578 and 962 CX gates. A Grover query bound omits reversible predicate evaluation, estimating M, hardware mapping and repeated preparation. Passing probes also enable strong classical pruning. These results establish amplification on specified circuits. They do not establish an end-to-end speed advantage.

## Verification and limits

The tests independently evaluate path membership by string ID, compare both solvers and evolve each of the 16 basis states for all pass/fail/unknown patterns on three networks. Comparing the whole output vector checks the sign, preserved data and zero flags. Tests also cover renamed and reordered inputs, schema errors, conflicts, mask conversion, budget overflow, exact theory, finite-shot sampling and agreement with notebook source. The notebook embeds the schema, examples and Python implementation and generates the plots and circuit drawings offline.

The public snapshot format supports exactly four faultable functions. Three active readings consume all seven qubits, even when one reading logically duplicates another. More active readings still return the complete classical answer and `quantum_status=over_budget`, with null sampling fields, zero shots and the required flag count. The implementation does not discard evidence to make a circuit fit.

Every path represents a verified fixed dependency for one epoch. Separate probes can describe known opposite directions. Unknown paths, load balancing, automatic failover, changing routes during measurement, partial degradation, noisy observations and root-cause or repair inference are outside this model. See [future adapter requirements](PACKET_TRACER_INTEGRATION_REQUIREMENTS.md).
