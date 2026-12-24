"""Bittensor v11 Subtensor client wrapper for Filigree dual-mechanism subnet operations.

Uses the native Bittensor v11 intent API:
  - bt.Subtensor(network)
  - bt.SetWeights(netuid, uids, weights, mechid=0|1) -> auto-selects CRv4 Drand timelocked commit
  - bt.SetChannelCommitment(netuid, mechid, channel, data) -> decoder SHA-256 hash commitment
  - bt.ServeAxon(netuid, ip, port) -> publishes HTTP axon endpoint
  - bt.SetMechanismCount / bt.SetHyperparameter -> 50/50 dual-mechanism & CRv4 config
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import bittensor as bt


@dataclass
class ChainWeightResult:
    mechid: int
    success: bool
    extrinsic_hash: Optional[str]
    block_hash: Optional[str]
    message: str


class FiligreeChainClient:
    """Thin Bittensor v11 chain adapter for validators and miners."""

    def __init__(
        self,
        network: str = "test",
        netuid: int = 1,
        wallet_name: Optional[str] = None,
        hotkey_name: Optional[str] = None,
    ) -> None:
        self.network = network
        self.netuid = int(netuid)
        self.subtensor = bt.Subtensor(network)
        self.wallet = (
            bt.Wallet(name=wallet_name, hotkey=hotkey_name)
            if wallet_name and hotkey_name
            else None
        )

    def subnet_status(self) -> dict:
        """Query live block, neuron count, and basic subnet metadata from Subtensor."""
        block = self.subtensor.block()
        metagraph = self.subtensor.metagraph(self.netuid)
        neurons = getattr(metagraph, "neurons", [])
        return {
            "network": self.network,
            "netuid": self.netuid,
            "block": int(block),
            "n_neurons": len(neurons),
        }

    def list_miner_endpoints(self) -> List[dict]:
        """Return registered neurons with their UID, hotkey, and served axon IP:port."""
        mg = self.subtensor.metagraph(self.netuid)
        out = []
        for n in getattr(mg, "neurons", []):
            axon = getattr(n, "axon_info", None)
            ip = getattr(axon, "ip", "0.0.0.0") if axon else "0.0.0.0"
            port = int(getattr(axon, "port", 0)) if axon else 0
            out.append(
                {
                    "uid": int(getattr(n, "uid", 0)),
                    "hotkey": str(getattr(n, "hotkey", "")),
                    "stake": float(getattr(n, "stake", 0.0)),
                    "ip": ip,
                    "port": port,
                    "url": f"http://{ip}:{port}" if port > 0 and ip != "0.0.0.0" else None,
                }
            )
        return out

    def publish_decoder_commitment(self, decoder_hash_hex: str, mechid: int = 0) -> dict:
        """Commit Blue miner's stateless decoder SHA-256 hash on-chain via SetChannelCommitment."""
        if self.wallet is None:
            raise RuntimeError("Wallet required to publish commitment")
        intent = bt.SetChannelCommitment(
            netuid=self.netuid,
            mechid=mechid,
            channel=0,
            data=f"filigree:v1:decoder:{decoder_hash_hex}",
        )
        res = self.subtensor.execute(intent, wallet=self.wallet)
        return {
            "success": bool(getattr(res, "success", True)),
            "extrinsic_hash": getattr(res, "extrinsic_hash", None),
            "block_hash": getattr(res, "block_hash", None),
        }

    def serve_axon(self, ip: str, port: int) -> dict:
        """Register HTTP axon endpoint on Subtensor."""
        if self.wallet is None:
            raise RuntimeError("Wallet required to serve axon")
        intent = bt.ServeAxon(netuid=self.netuid, ip=ip, port=int(port), protocol=4, version=1)
        res = self.subtensor.execute(intent, wallet=self.wallet)
        return {
            "success": bool(getattr(res, "success", True)),
            "extrinsic_hash": getattr(res, "extrinsic_hash", None),
        }

    def submit_mechanism_weights(
        self,
        *,
        mechid: int,
        uids: List[int],
        weights: List[float],
        force_crv4: bool = False,
    ) -> ChainWeightResult:
        """Submit normalized weights for mechid=0 (Blue) or mechid=1 (Red) via Bittensor v11."""
        if self.wallet is None:
            raise RuntimeError("Wallet required to submit weights")
        if force_crv4:
            intent = bt.CommitWeights(
                netuid=self.netuid,
                uids=uids,
                weights=weights,
                mechid=int(mechid),
                commit_reveal_version=4,
            )
        else:
            intent = bt.SetWeights(
                netuid=self.netuid,
                uids=uids,
                weights=weights,
                mechid=int(mechid),
            )
        res = self.subtensor.execute(intent, wallet=self.wallet)
        return ChainWeightResult(
            mechid=int(mechid),
            success=bool(getattr(res, "success", True)),
            extrinsic_hash=getattr(res, "extrinsic_hash", None),
            block_hash=getattr(res, "block_hash", None),
            message=str(getattr(res, "message", "OK")),
        )
