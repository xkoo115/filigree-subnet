"""Subtensor EVM client for FiligreeRegistry (C2PA Soft-Binding On-Chain Anchor)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from web3 import Web3

SUBTENSOR_EVM_TESTNET_RPC = "https://test.chain.opentensor.ai"
SUBTENSOR_EVM_TESTNET_CHAIN_ID = 945

DEFAULT_ARTIFACT_PATH = Path(__file__).resolve().parent.parent / "contracts" / "FiligreeRegistry.json"


@dataclass
class ProvenanceRecord:
    payload_id: int
    issuer: str
    content_hash: str
    decoder_hash: str
    c2pa_manifest_uri: str
    anchored_at: int

    @property
    def is_anchored(self) -> bool:
        return self.anchored_at > 0

    def to_dict(self) -> dict:
        return {
            "payload_id": self.payload_id,
            "payload_hex": f"0x{self.payload_id:016X}",
            "issuer": self.issuer,
            "content_hash": self.content_hash,
            "decoder_hash": self.decoder_hash,
            "c2pa_manifest_uri": self.c2pa_manifest_uri,
            "anchored_at": self.anchored_at,
            "is_anchored": self.is_anchored,
        }


def load_artifact(path: Path = DEFAULT_ARTIFACT_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class FiligreeRegistryClient:
    """Thin Web3 client for deploying, anchoring, and verifying on FiligreeRegistry.sol."""

    def __init__(
        self,
        w3: Web3,
        contract_address: Optional[str] = None,
        artifact_path: Path = DEFAULT_ARTIFACT_PATH,
    ) -> None:
        self.w3 = w3
        self.artifact = load_artifact(artifact_path)
        self.address = Web3.to_checksum_address(contract_address) if contract_address else None
        self.contract = (
            self.w3.eth.contract(address=self.address, abi=self.artifact["abi"])
            if self.address
            else None
        )

    @classmethod
    def connect(
        cls,
        rpc_url: str = SUBTENSOR_EVM_TESTNET_RPC,
        contract_address: Optional[str] = None,
    ) -> "FiligreeRegistryClient":
        w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 20}))
        return cls(w3=w3, contract_address=contract_address)

    def deploy(self, private_key: Optional[str] = None, from_address: Optional[str] = None) -> tuple[str, str]:
        """Deploy FiligreeRegistry and return (contract_address, tx_hash)."""
        factory = self.w3.eth.contract(abi=self.artifact["abi"], bytecode=self.artifact["bytecode"])
        if private_key:
            acct = self.w3.eth.account.from_key(private_key)
            tx = factory.constructor().build_transaction(
                {
                    "from": acct.address,
                    "nonce": self.w3.eth.get_transaction_count(acct.address),
                    "chainId": self.w3.eth.chain_id,
                    "gasPrice": self.w3.eth.gas_price,
                }
            )
            signed = acct.sign_transaction(tx)
            tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        else:
            sender = from_address or self.w3.eth.accounts[0]
            tx_hash = factory.constructor().transact({"from": sender})
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        addr = Web3.to_checksum_address(receipt["contractAddress"])
        self.address = addr
        self.contract = self.w3.eth.contract(address=addr, abi=self.artifact["abi"])
        return addr, tx_hash.hex()

    def anchor(
        self,
        payload_id: int,
        content_hash_hex: str,
        decoder_hash_hex: str,
        c2pa_manifest_uri: str,
        *,
        private_key: Optional[str] = None,
        from_address: Optional[str] = None,
    ) -> str:
        """Anchor a 64-bit watermark payload on-chain and return the tx hash."""
        if self.contract is None:
            raise RuntimeError("Contract not deployed or attached")
        c_bytes = bytes.fromhex(content_hash_hex.removeprefix("0x"))
        d_bytes = bytes.fromhex(decoder_hash_hex.removeprefix("0x"))
        fn = self.contract.functions.anchor(int(payload_id), c_bytes, d_bytes, c2pa_manifest_uri)
        if private_key:
            acct = self.w3.eth.account.from_key(private_key)
            tx = fn.build_transaction(
                {
                    "from": acct.address,
                    "nonce": self.w3.eth.get_transaction_count(acct.address),
                    "chainId": self.w3.eth.chain_id,
                    "gasPrice": self.w3.eth.gas_price,
                }
            )
            signed = acct.sign_transaction(tx)
            tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        else:
            sender = from_address or self.w3.eth.accounts[0]
            tx_hash = fn.transact({"from": sender})
        self.w3.eth.wait_for_transaction_receipt(tx_hash)
        return tx_hash.hex()

    def verify(self, payload_id: int) -> ProvenanceRecord:
        if self.contract is None:
            raise RuntimeError("Contract not deployed or attached")
        issuer, content_hash, decoder_hash, uri, anchored_at = self.contract.functions.verify(
            int(payload_id)
        ).call()
        return ProvenanceRecord(
            payload_id=int(payload_id),
            issuer=issuer,
            content_hash="0x" + content_hash.hex(),
            decoder_hash="0x" + decoder_hash.hex(),
            c2pa_manifest_uri=uri,
            anchored_at=int(anchored_at),
        )
