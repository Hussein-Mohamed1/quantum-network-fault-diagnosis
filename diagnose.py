"""Command line entry point for a JSON snapshot."""
import argparse
import json

from experiments import diagnose
from network import load_network


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("network", help="Path to a version 1 network JSON file")
    args = parser.parse_args()
    try:
        result = diagnose(load_network(args.network))
    except (ValueError, OSError) as error:
        parser.exit(2, f"QuantumTrace: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
