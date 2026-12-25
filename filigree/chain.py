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
        self.subtensor = None
        try:
            self.subtensor = bt.Subtensor(network)
        except Exception:
            self.subtensor = None
        self.wallet = (
            bt.Wallet(name=wallet_name, hotkey=hotkey_name)
            if wallet_name and hotkey_name
            else None
        )

    def _https_rpc_url(self) -> str:
        if self.network in ("finney", "main", "mainnet"):
            return "https://entrypoint-finney.opentensor.ai:443"
        return "https://test.chain.opentensor.ai"

    def subnet_status(self) -> dict:
        """Query live block, neuron count, CRv4, and dual-mechanism state from Subtensor."""
        if self.subtensor is not None:
            try:
                block = int(self.subtensor.block)
                neurons = self.subtensor.read("neurons", netuid=self.netuid)
                return {
                    "network": self.network,
                    "netuid": self.netuid,
                    "block": block,
                    "n_neurons": len(neurons),
                }
            except Exception:
                pass

        # HTTPS JSON-RPC fallback (works cleanly behind WebSocket-blocking proxies)
        from substrateinterface import SubstrateInterface

        si = SubstrateInterface(url=self._https_rpc_url(), ss58_format=42)
        block = int(si.get_block_header()["header"]["number"])
        n_neurons = int(si.query("SubtensorModule", "SubnetworkN", [self.netuid]).value or 0)
        owner = str(si.query("SubtensorModule", "SubnetOwner", [self.netuid]).value or "")
        crv4 = bool(si.query("SubtensorModule", "CommitRevealWeightsEnabled", [self.netuid]).value)
        mech_count = int(si.query("SubtensorModule", "MechanismCountCurrent", [self.netuid]).value or 1)
        return {
            "network": self.network,
            "netuid": self.netuid,
            "block": block,
            "n_neurons": n_neurons,
            "owner": owner,
            "crv4_enabled": crv4,
            "mechanism_count": mech_count,
        }

    def list_miner_endpoints(self) -> List[dict]:
        """Return registered neurons with their UID, hotkey, and served axon IP:port."""
        neurons = self.subtensor.read("neurons", netuid=self.netuid)
        out = []
        for n in neurons:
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
            "success": bool(res.success),
            "extrinsic_hash": res.extrinsic_id,
            "block_hash": res.block_hash,
        }

    def serve_axon(self, ip: str, port: int) -> dict:
        """Register HTTP axon endpoint on Subtensor."""
        if self.wallet is None:
            raise RuntimeError("Wallet required to serve axon")
        intent = bt.ServeAxon(netuid=self.netuid, ip=ip, port=int(port), protocol=4, version=1)
        res = self.subtensor.execute(intent, wallet=self.wallet)
        return {
            "success": bool(res.success),
            "extrinsic_hash": res.extrinsic_id,
        }

    def _load_hotkey_keypair(self):
        import json
        from pathlib import Path
        from substrateinterface import Keypair

        path = Path(self.wallet.hotkey_file.path)
        data = json.loads(path.read_text())
        if "secretSeed" in data:
            return Keypair.create_from_seed(data["secretSeed"], ss58_format=42)
        return Keypair.create_from_mnemonic(data["secretPhrase"], ss58_format=42)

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
        if self.subtensor is not None:
            try:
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
                    success=bool(res.success),
                    extrinsic_hash=res.extrinsic_id,
                    block_hash=res.block_hash,
                    message=str(res.message or "OK"),
                )
            except Exception:
                pass

        # HTTPS JSON-RPC fallback with native bittensor_core CRv4 Drand timelock encryption
        import bittensor_core as _core
        from bittensor.sp_core import ss58_decode
        from substrateinterface import SubstrateInterface

        si = SubstrateInterface(url=self._https_rpc_url(), ss58_format=42)
        hk_kp = self._load_hotkey_keypair()
        u16_max = 65535
        max_w = max(weights) if weights else 1.0
        if max_w <= 0:
            max_w = 1.0
        vals = [max(1, min(u16_max, int(round((w / max_w) * u16_max)))) for w in weights]
        cur_blk = int(si.get_block_header()["header"]["number"])
        cr_enabled = bool(si.query("SubtensorModule", "CommitRevealWeightsEnabled", [self.netuid]).value)
        if cr_enabled or force_crv4:
            tempo = int(si.query("SubtensorModule", "Tempo", [self.netuid]).value or 360)
            reveal_p = int(si.query("SubtensorModule", "RevealPeriodEpochs", [self.netuid]).value or 1)
            last_ep = int(si.query("SubtensorModule", "LastEpochBlock", [self.netuid]).value or 0)
            pend_ep = int(si.query("SubtensorModule", "PendingEpochAt", [self.netuid]).value or 0)
            ep_idx = int(si.query("SubtensorModule", "SubnetEpochIndex", [self.netuid]).value or 0)
            since_step = int(si.query("SubtensorModule", "BlocksSinceLastStep", [self.netuid]).value or 0)
            commit_bytes, reveal_round = _core.get_encrypted_commit_v2(
                uids=[int(u) for u in uids],
                weights=vals,
                version_key=0,
                last_epoch_block=last_ep,
                pending_epoch_at=pend_ep,
                subnet_epoch_index=ep_idx,
                tempo=tempo,
                blocks_since_last_step=since_step,
                current_block=cur_blk,
                subnet_reveal_period_epochs=reveal_p,
                block_time=12.0,
                hotkey=bytes(ss58_decode(hk_kp.ss58_address)),
            )
            call = si.compose_call(
                call_module="SubtensorModule",
                call_function="commit_timelocked_mechanism_weights",
                call_params={
                    "netuid": self.netuid,
                    "mecid": int(mechid),
                    "commit": list(commit_bytes),
                    "reveal_round": int(reveal_round),
                    "commit_reveal_version": 4,
                },
            )
            msg = f"CRv4 timelock commit (reveal_round={reveal_round})"
        else:
            call = si.compose_call(
                call_module="SubtensorModule",
                call_function="set_mechanism_weights",
                call_params={
                    "netuid": self.netuid,
                    "mecid": int(mechid),
                    "dests": [int(u) for u in uids],
                    "weights": vals,
                    "version_key": 0,
                },
            )
            msg = "Direct mechanism weights"
        ext = si.create_signed_extrinsic(call=call, keypair=hk_kp)
        rec = si.submit_extrinsic(ext, wait_for_inclusion=False)
        return ChainWeightResult(
            mechid=int(mechid),
            success=True,
            extrinsic_hash=str(rec.extrinsic_hash),
            block_hash=None,
            message=msg,
        )
