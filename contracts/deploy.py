"""Deploy FiligreeRegistry.sol to Bittensor Subtensor EVM Testnet (Chain ID 945).

Usage:
    EVM_PRIVATE_KEY=0x... python contracts/deploy.py [--rpc https://test.chain.opentensor.ai]
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from filigree.evm import SUBTENSOR_EVM_TESTNET_RPC, FiligreeRegistryClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy FiligreeRegistry to Subtensor EVM")
    parser.add_argument("--rpc", default=SUBTENSOR_EVM_TESTNET_RPC)
    parser.add_argument("--out", default="contracts/deployment_testnet.json")
    args = parser.parse_args()

    pk = os.environ.get("EVM_PRIVATE_KEY")
    if not pk:
        raise SystemExit("Set EVM_PRIVATE_KEY environment variable with a funded Subtensor EVM testnet key.")

    client = FiligreeRegistryClient.connect(args.rpc)
    if not client.w3.is_connected():
        raise SystemExit(f"Could not connect to RPC: {args.rpc}")

    addr, tx_hash = client.deploy(private_key=pk)
    info = {
        "network": "subtensor-evm-testnet",
        "rpc": args.rpc,
        "chain_id": client.w3.eth.chain_id,
        "contract_address": addr,
        "deploy_tx_hash": tx_hash if tx_hash.startswith("0x") else "0x" + tx_hash,
        "deployed_at": datetime.now(timezone.utc).isoformat(),
    }
    out = Path(args.out)
    out.write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
