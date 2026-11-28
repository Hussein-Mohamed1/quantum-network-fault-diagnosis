"""Validated JSON boundary for a snapshot with four modeled functions."""
import json
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA = json.loads(Path(__file__).with_name("network.schema.json").read_text("utf-8"))


@dataclass(frozen=True)
class Component:
    id: str
    name: str
    type: str


@dataclass(frozen=True)
class Probe:
    id: str
    type: str
    source: str
    destination: str
    path: tuple[str, ...]
    observation: str


@dataclass(frozen=True)
class Network:
    id: str
    name: str
    components: tuple[Component, ...]
    monitors: tuple[Component, ...]
    connections: tuple[tuple[str, str], ...]
    probes: tuple[Probe, ...]
    component_states: tuple[tuple[str, str], ...]

    @property
    def mapping(self):
        return {component.id: i for i, component in enumerate(self.components)}

    def constraints(self):
        index = self.mapping
        paths = [tuple(index[node] for node in p.path) for p in self.probes]
        observed = [{"pass": True, "fail": False, "unknown": None}[p.observation]
                    for p in self.probes]
        for node, state in self.component_states:
            paths.append((index[node],))
            observed.append({"healthy": True, "faulty": False, "unknown": None}[state])
        return tuple(paths), tuple(observed)

    def encode(self, faulty_ids):
        index = self.mapping
        mask = 0
        for node in faulty_ids:
            if node not in index:
                raise ValueError(f"Unknown faultable component {node!r}")
            mask |= 1 << index[node]
        return mask

    def decode(self, mask):
        if type(mask) is not int or not 0 <= mask < 1 << len(self.components):
            raise ValueError(f"Fault mask out of range: {mask!r}")
        faulty = [c for i, c in enumerate(self.components) if mask & (1 << i)]
        return dict(mask=mask, bits=format(mask, f"0{len(self.components)}b"),
                    ids=[c.id for c in faulty], names=[c.name for c in faulty])


def unique_ids(items, field):
    ids = {item.id for item in items}
    if len(ids) != len(items):
        raise ValueError(f"{field}: IDs must be unique")
    return ids


def parse_network(raw):
    error = next(Draft202012Validator(SCHEMA).iter_errors(raw), None)
    if error:
        raise ValueError(f"{error.json_path}: {error.message}")
    components = tuple(Component(**item) for item in raw["components"])
    monitors = tuple(Component(**item) for item in raw.get("monitors", []))
    nodes = unique_ids(components + monitors, "components/monitors")
    faultable = {c.id for c in components}
    connections = tuple(tuple(edge) for edge in raw["connections"])
    edges = {frozenset(edge) for edge in connections}
    if len(edges) != len(connections) or any(edge - nodes for edge in edges):
        raise ValueError("connections: duplicate edge or unknown endpoint")
    observations = raw.get("observations", {})
    probes = []
    for item in raw["probes"]:
        probe = Probe(**{**item, "path": tuple(item["path"])},
                      observation=observations.get(item["id"], "unknown"))
        path = list(probe.path)
        if set(path) - faultable:
            raise ValueError(f"{probe.id}: path must contain declared faultable IDs")
        for endpoint, end in [(probe.source, path[0]), (probe.destination, path[-1])]:
            if endpoint not in nodes or (endpoint in faultable and endpoint != end):
                raise ValueError(f"{probe.id}: endpoint {endpoint!r} missing or misplaced")
        if probe.source != path[0]:
            path.insert(0, probe.source)
        if probe.destination != path[-1]:
            path.append(probe.destination)
        if any(frozenset(pair) not in edges for pair in zip(path, path[1:])):
            raise ValueError(f"{probe.id}: consecutive path nodes need a declared connection")
        probes.append(probe)
    probe_ids = unique_ids(probes, "probes")
    states = raw.get("component_states", {})
    if observations.keys() - probe_ids or states.keys() - faultable:
        raise ValueError("observations/component_states: unknown ID")
    return Network(raw["id"], raw["name"], components, monitors, connections,
                   tuple(probes), tuple(states.items()))


def parse_json(source):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON key {key!r}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError(f"Invalid JSON number {value}")

    return parse_network(json.loads(source, object_pairs_hook=unique_keys,
                                    parse_constant=invalid_constant))


def load_network(path):
    return parse_json(Path(path).read_text("utf-8"))
