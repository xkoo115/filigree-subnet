"""Tests for FiligreeRegistry.sol compilation artifact, ABI, and Subtensor EVM client."""

from __future__ import annotations

from web3 import Web3

from filigree.evm import FiligreeRegistryClient, load_artifact


def test_registry_artifact_abi_and_bytecode() -> None:
    art = load_artifact()
    assert art["contractName"] == "FiligreeRegistry"
    assert art["bytecode"].startswith("0x") and len(art["bytecode"]) > 200
    fn_names = {entry["name"] for entry in art["abi"] if entry.get("type") == "function"}
    assert {"anchor", "verify", "isAnchored", "records", "totalAnchored"}.issubset(fn_names)
    ev_names = {entry["name"] for entry in art["abi"] if entry.get("type") == "event"}
    assert "ProvenanceAnchored" in ev_names


def test_registry_calldata_encoding() -> None:
    w3 = Web3()
    art = load_artifact()
    c = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    payload_id = 0x9F4A2C817E03D5B6
    c_hash = bytes.fromhex("11" * 32)
    d_hash = bytes.fromhex("22" * 32)
    data = c.encode_abi("anchor", args=[payload_id, c_hash, d_hash, "ipfs://bafybeifiligree"])
    assert data.startswith("0x") and len(data) > 200
    # Verify client instantiates cleanly with checksummed address
    client = FiligreeRegistryClient(w3=w3, contract_address="0x" + "ab" * 20)
    assert client.address is not None
