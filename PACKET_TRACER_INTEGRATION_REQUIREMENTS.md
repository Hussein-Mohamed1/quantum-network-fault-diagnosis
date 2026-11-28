# Packet Tracer adapter data requirements

The integration boundary is a UTF-8 JSON snapshot accepted by `network.load_network`. An external adapter may eventually emit this file. The engine and standalone notebook run entirely offline. This repository implements the consumer of the snapshot.

## Baseline inventory and forwarding

| Extract from the baseline or an operator-maintained model | Map to JSON |
| --- | --- |
| Stable network identity and display name | version = 1, id, name |
| Four things whose modeled functions can fail independently | components, each with stable id, name and type. A logical DNS service and its host can be separate only if probes and fault definitions distinguish the functions. |
| Known-good measurement endpoints | monitors, each with id, name and type. An endpoint with uncertain health should instead be modeled among the four components or excluded. |
| Expected physical or logical dependencies in the healthy snapshot | connections as undirected pairs. Represent a faultable link with its own ID and connect each adjacent endpoint to it. Represent a service dependency with a logical edge. |
| Each test's protocol, originating endpoint, destination and confirmed forwarding/service dependencies | probes with a stable id, type, source, destination and ordered path through the four-component inventory. Include each required faultable endpoint. |
| Baseline revision, measurement epoch and evidence provenance | metadata, using adapter-defined keys. These fields do not affect diagnosis. |

Keep the healthy topology when diagnosing an outage. Removing a failed link from the baseline would remove a possible explanation. Preserve IDs across exports, including when a display name changes. Keep component ordering stable if comparing raw bitstrings between snapshots. Otherwise compare diagnoses by ID.

An interface list or a graph of cables cannot establish the probe path. Obtain the intended forwarding path and required service dependencies from a verified baseline traversal, a pinned test configuration or an operator-supplied mapping. Also account for the return path when the test requires a reply. Export a probe only when its whole success condition is representable by the fixed-path model. Known asymmetric one-way tests can have separate definitions. If failover, ECMP or return-path uncertainty prevents a verified path, omit the unsupported probe and explain why in metadata. A probe with an established path and unavailable current telemetry can remain with an unknown reading.

## Current observations

Collect readings in a single interval over which component states and modeled dependencies can reasonably be treated as fixed. Align each measurement to its baseline probe ID. A successful test gives `pass`. A completed test that detects loss of the modeled function gives `fail`. A test that did not run, a missing response from the measurement system, or an untrustworthy measurement gives `unknown`. Omission also means unknown. Preserve distinct, credible conflicting reports using separate probe IDs and the same path where appropriate.

Populate `component_states` only for independently observed function health. For example, a trusted function-level management test can identify a failed endpoint. A simulated injected-fault list, expected solution file, administrative action or configuration difference alone is not such a measurement. Keep experiment labels in a separate harness, keyed by snapshot ID, for evaluation after diagnosis. Metadata is inert, but labels should stay outside exported evidence.

## Acceptance example

Use [the ring snapshot](examples/ring.json) as an adapter fixture. It declares two probes between the same endpoints with different fixed paths. The clockwise pass clears three components. The counterclockwise failure leaves only the west service, mask 1000 in the supplied order. Export that snapshot, call `python diagnose.py examples/ring.json` and compare the named solution. Remove the failure observation and both an all-healthy ring and a faulty west service fit.

Validate the produced file with the supplied parser, including ID uniqueness, endpoint positions and consecutive adjacency. Surface a validation error to the adapter operator with the snapshot and probe ID. A valid file with inconsistent evidence yields an empty diagnosis set. Above three known readings the engine returns the complete classical result and reports the quantum budget limit. The adapter only supplies observations and topology. No repair or configuration-write interface is needed.
