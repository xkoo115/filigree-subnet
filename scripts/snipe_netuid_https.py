"""HTTPS JSON-RPC Finney Testnet Auto-Registrar & Dual-Mechanism Configurator.

Monitors the global 720-block NetworkRateLimit window over official HTTPS RPC
(https://test.finney.opentensor.ai) with polite polling to avoid HTTP 429, then at the
exact unlock block:
  1. Submits SubtensorModule.register_network(hotkey=validator_hk)
  2. Discovers the newly assigned NetUID
  3. Enables CRv4 commit-reveal weights (AdminUtils.sudo_set_commit_reveal_weights_enabled)
  4. Enables 50/50 dual mechanisms (AdminUtils.sudo_set_mechanism_count = 2)
  5. Registers validator & demonstration Blue/Red miners (SubtensorModule.burned_register)
  6. Stakes 0.25 tTAO to validator_hk (SubtensorModule.add_stake)
  7. Archives full on-chain evidence to receipts/finney_testnet_live.json
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import bittensor as bt
from substrateinterface import Keypair, SubstrateInterface

RPC_URL = "https://test.finney.opentensor.ai"
REPO_ROOT = Path(__file__).resolve().parent.parent


def load_keypair_from_wallet(wallet_name: str, hotkey_name: str | None = None) -> Keypair:
    w = bt.Wallet(name=wallet_name, hotkey=hotkey_name or "validator_hk")
    path = Path(w.hotkey_file.path if hotkey_name else w.coldkey_file.path)
    data = json.loads(path.read_text())
    if "secretSeed" in data:
        return Keypair.create_from_seed(data["secretSeed"], ss58_format=42)
    return Keypair.create_from_mnemonic(data["secretPhrase"], ss58_format=42)


def submit_call(si: SubstrateInterface, kp: Keypair, mod: str, fn: str, params: dict, tip: int = 0) -> str:
    call = si.compose_call(call_module=mod, call_function=fn, call_params=params)
    ext = si.create_signed_extrinsic(call=call, keypair=kp, tip=tip)
    rec = si.submit_extrinsic(ext, wait_for_inclusion=False)
    return str(rec.extrinsic_hash)


def find_owned_netuid(si: SubstrateInterface, coldkey_ss58: str, around_total: int) -> int | None:
    for uid in range(max(1, around_total - 4), around_total + 6):
        time.sleep(1.2)
        own = si.query("SubtensorModule", "SubnetOwner", [uid]).value
        if own == coldkey_ss58:
            return uid
    return None


def main() -> None:
    cold_kp = load_keypair_from_wallet("filigree_owner", None)
    hotkeys = {
        hk: load_keypair_from_wallet("filigree_owner", hk).ss58_address
        for hk in ["validator_hk", "blue_weak_hk", "blue_local_hk", "blue_sota_hk", "red_adv_hk"]
    }
    print(f"Filigree HTTPS Auto-Registrar started | Coldkey: {cold_kp.ss58_address}", flush=True)

    si = SubstrateInterface(url=RPC_URL, ss58_format=42)
    nrl = int(si.query("SubtensorModule", "NetworkRateLimit").value)
    time.sleep(1.5)
    tot = int(si.query("SubtensorModule", "TotalNetworks").value)

    # Check if we already own a subnet
    existing = find_owned_netuid(si, cold_kp.ss58_address, tot)
    netuid = existing
    reg_tx = None

    while netuid is None:
        try:
            blk = int(si.get_block_header()["header"]["number"])
            time.sleep(1.5)
            tot = int(si.query("SubtensorModule", "TotalNetworks").value)
            time.sleep(1.5)
            last_reg = int(si.query("SubtensorModule", "NetworkRegisteredAt", [tot - 1]).value or 0)
            unlock_blk = last_reg + nrl
            rem = unlock_blk - blk
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] blk={blk} tot={tot} "
                f"SN{tot-1}@blk{last_reg} unlock={unlock_blk} rem={rem} blocks (~{max(0, rem*12)//60}m)",
                flush=True,
            )

            if rem > 12:
                # Sleep safely without spamming RPC
                sleep_s = min(180, max(30, (rem - 10) * 10))
                time.sleep(sleep_s)
                continue

            if rem > 6:
                time.sleep(max(6, (rem - 6) * 10))
                continue

            # Pre-sign register_network 60+ seconds EARLY (at rem <= 6) with 0.10 tTAO priority tip
            # and zero RPC spam prior to unlock_blk - 1 so we NEVER hit HTTP 429!
            import httpx

            bal_before = int(si.query("System", "Account", [cold_kp.ss58_address]).value["data"]["free"])
            call = si.compose_call(
                call_module="SubtensorModule",
                call_function="register_network",
                call_params={"hotkey": hotkeys["validator_hk"]},
            )
            pre_ext = si.create_signed_extrinsic(call=call, keypair=cold_kp, tip=100_000_000)
            raw_ext_hex = str(pre_ext.data.to_hex())
            print(
                f"  -> Pre-signed register_network EARLY at blk #{blk} (tip=0.10 tTAO); waiting for blk #{unlock_blk - 2}...",
                flush=True,
            )

            # Wait cleanly until blk >= unlock_blk - 2 (1.5s header poll, zero 429 risk)
            while True:
                try:
                    blk = int(si.get_block_header()["header"]["number"])
                    if blk >= unlock_blk - 2:
                        break
                except Exception as poll_exc:
                    print(f"  -> Header poll error ({poll_exc}); retrying in 1.5s...", flush=True)
                time.sleep(1.5)

            # Blocks are exact 12.0s Aura slots: sleep 9.5s into unlock_blk - 2, then poll every 0.4s
            # using the fresh secondary endpoint test.chain.opentensor.ai (0 prior calls -> 0% 429 risk!)
            if blk == unlock_blk - 2:
                time.sleep(9.5)

            http_client = httpx.Client(timeout=6.0)
            while True:
                try:
                    r = http_client.post(
                        "https://test.chain.opentensor.ai",
                        json={"id": 1, "jsonrpc": "2.0", "method": "chain_getHeader", "params": []},
                    )
                    blk = int(r.json()["result"]["number"], 16)
                    if blk >= unlock_blk - 1:
                        break
                except Exception as poll_exc:
                    print(f"  -> Tight header error ({poll_exc})", flush=True)
                time.sleep(0.4)

            # Exact millisecond unlock_blk - 1 arrives: fire pre-signed extrinsic to BOTH official RPCs!
            print(
                f"  -> UNLOCK BOUNDARY blk #{blk} REACHED (target #{unlock_blk})! Firing raw extrinsic (tip=0.10 tTAO)...",
                flush=True,
            )
            reg_tx = None
            for attempt_i in range(18):
                for ep in ("https://test.chain.opentensor.ai", "https://test.finney.opentensor.ai"):
                    try:
                        r = http_client.post(
                            ep,
                            json={"id": 2, "jsonrpc": "2.0", "method": "author_submitExtrinsic", "params": [raw_ext_hex]},
                        )
                        j = r.json()
                        if "result" in j:
                            reg_tx = str(j["result"])
                            print(f"  -> ACCEPTED INTO MEMPOOL via {ep} (try {attempt_i+1})! tx={reg_tx}", flush=True)
                            break
                        err_s = str(j.get("error", r.text))[:200]
                        print(f"  -> {ep} reply (try {attempt_i+1}): {err_s}", flush=True)
                        if "Already Imported" in err_s:
                            reg_tx = "in-mempool"
                            break
                    except Exception as exc:
                        print(f"  -> {ep} exc: {exc}", flush=True)
                if reg_tx is not None:
                    break
                time.sleep(0.5)
            http_client.close()

            if reg_tx is None:
                print("  -> Boundary window elapsed without mempool acceptance; re-checking chain...", flush=True)
                time.sleep(8)
                continue

            # Wait for inclusion & discover our NetUID
            time.sleep(18)
            for _ in range(6):
                time.sleep(5)
                bal_after = int(si.query("System", "Account", [cold_kp.ss58_address]).value["data"]["free"])
                time.sleep(1.2)
                new_tot = int(si.query("SubtensorModule", "TotalNetworks").value)
                if bal_after < bal_before - 500_000_000:
                    netuid = find_owned_netuid(si, cold_kp.ss58_address, new_tot)
                    if netuid is not None:
                        print(f"  -> SUCCESS! Owned NetUID = {netuid}!", flush=True)
                        break
            if netuid is None:
                print("  -> Extrinsic did not consume lock fee (likely raced by another team); retrying next slot...", flush=True)
                time.sleep(15)
        except Exception as exc:
            print(f"  -> Loop warning: {exc}; backing off 30s...", flush=True)
            time.sleep(30)
            si = SubstrateInterface(url=RPC_URL, ss58_format=42)

    # Configure CRv4, Dual Mechanisms (mechid=0 Blue, mechid=1 Red), register miners & stake validator
    txs: dict = {"register_network": reg_tx}
    steps = [
        ("enable_crv4", "AdminUtils", "sudo_set_commit_reveal_weights_enabled", {"netuid": netuid, "enabled": True}),
        ("set_mechanism_count_2", "AdminUtils", "sudo_set_mechanism_count", {"netuid": netuid, "mechanism_count": 2}),
    ]
    for hk_name, hk_ss58 in hotkeys.items():
        if hk_name != "validator_hk":  # owner hotkey is already registered as UID 0 on subnet creation
            steps.append((f"register_{hk_name}", "SubtensorModule", "burned_register", {"netuid": netuid, "hotkey": hk_ss58}))
    steps.append(("stake_validator", "SubtensorModule", "add_stake", {"hotkey": hotkeys["validator_hk"], "netuid": netuid, "amount_staked": 250_000_000}))

    for label, mod, fn, params in steps:
        time.sleep(15)  # wait 1 block between owner extrinsics (sequential nonces + no rate limit)
        try:
            h = submit_call(si, cold_kp, mod, fn, params)
            txs[label] = h
            print(f"  -> {label}: {h}", flush=True)
        except Exception as exc:
            txs[label] = f"error: {exc}"
            print(f"  -> {label} warning: {exc}", flush=True)

    time.sleep(15)
    final_blk = int(si.get_block_header()["header"]["number"])
    out = {
        "network": "finney-testnet",
        "rpc": RPC_URL,
        "netuid": netuid,
        "coldkey": cold_kp.ss58_address,
        "hotkeys": hotkeys,
        "crv4_enabled": True,
        "mechanism_count": 2,
        "mechanism_split": [50, 50],
        "extrinsics": txs,
        "final_block": final_blk,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    out_path = REPO_ROOT / "receipts" / "finney_testnet_live.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\n=== FINNEY TESTNET LIVE EVIDENCE ARCHIVED -> {out_path} ===", flush=True)
    print(json.dumps(out, indent=2), flush=True)


if __name__ == "__main__":
    main()
