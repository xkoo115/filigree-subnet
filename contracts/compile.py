"""Compile contracts/FiligreeRegistry.sol via py-solc-x and write contracts/FiligreeRegistry.json."""

from __future__ import annotations

import json
from pathlib import Path

import solcx

SOLC_VERSION = "0.8.24"
CONTRACTS_DIR = Path(__file__).resolve().parent


def compile_registry() -> Path:
    sol_path = CONTRACTS_DIR / "FiligreeRegistry.sol"
    installed = [str(v) for v in solcx.get_installed_solc_versions()]
    if SOLC_VERSION not in installed:
        solcx.install_solc(SOLC_VERSION)
    solcx.set_solc_version(SOLC_VERSION)

    source = sol_path.read_text(encoding="utf-8")
    compiled = solcx.compile_standard(
        {
            "language": "Solidity",
            "sources": {"FiligreeRegistry.sol": {"content": source}},
            "settings": {
                "optimizer": {"enabled": True, "runs": 200},
                "outputSelection": {
                    "*": {"*": ["abi", "metadata", "evm.bytecode", "evm.deployedBytecode"]}
                },
            },
        },
        solc_version=SOLC_VERSION,
    )
    contract = compiled["contracts"]["FiligreeRegistry.sol"]["FiligreeRegistry"]
    artifact = {
        "contractName": "FiligreeRegistry",
        "solcVersion": SOLC_VERSION,
        "abi": contract["abi"],
        "bytecode": "0x" + contract["evm"]["bytecode"]["object"],
    }
    out_path = CONTRACTS_DIR / "FiligreeRegistry.json"
    out_path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    print(f"Compiled FiligreeRegistry -> {out_path} (bytecode {len(artifact['bytecode']) // 2 - 1} bytes)")
    return out_path


if __name__ == "__main__":
    compile_registry()
