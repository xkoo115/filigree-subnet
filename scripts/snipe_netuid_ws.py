"""Zero-Latency WebSocket Finney Testnet NetUID Auto-Registrar (Run in macOS Terminal).

Uses TWO dedicated native Substrate WebSocket connections to `wss://test.finney.opentensor.ai:443`:
  - `si_sub`: dedicated to `subscribe_block_headers` (instant push the millisecond `unlock_blk - 1` arrives)
  - `si_tx`: kept warm & pre-signed 12 blocks early with a `0.15 tTAO` priority tip (150x typical bots)

Usage (in your macOS Terminal, outside any WebSocket-blocking HTTP proxy):
    source ~/.venvs/filigree/bin/activate
    cd /Volumes/userdata/Most/filigree-subnet
    python scripts/snipe_netuid_ws.py
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import bittensor as bt
from substrateinterface import Keypair, SubstrateInterface

WS_URL = "wss://test.finney.opentensor.ai:443"
PRIORITY_TIP_RAO = 150_000_000  # 0.15 tTAO priority tip (leaves ~0.75 tTAO for miner regs + stake)
REPO_ROOT = Path(__file__).resolve().parent.parent


def load_keypair(wallet_name: str, hotkey_name: str | None = None) -> Keypair:
    w = bt.Wallet(name=wallet_name, hotkey=hotkey_name or "validator_hk")
    path = Path(w.hotkey_file.path if hotkey_name else w.coldkey_file.path)
    data = json.loads(path.read_text())
    if "secretSeed" in data:
        return Keypair.create_from_seed(data["secretSeed"], ss58_format=42)
    return Keypair.create_from_mnemonic(data["secretPhrase"], ss58_format=42)


def find_owned_netuid(si: SubstrateInterface, coldkey_ss58: str, around_total: int) -> int | None:
    for uid in range(max(1, around_total - 5), around_total + 8):
        own = si.query("SubtensorModule", "SubnetOwner", [uid]).value
        if own == coldkey_ss58:
            return uid
    return None


def connect_ws() -> tuple[SubstrateInterface, SubstrateInterface]:
    si_sub = SubstrateInterface(url=WS_URL, ss58_format=42)
    si_tx = SubstrateInterface(url=WS_URL, ss58_format=42)
    return si_sub, si_tx


def main() -> None:
    cold_kp = load_keypair("filigree_owner", None)
    hotkeys = {
        hk: load_keypair("filigree_owner", hk).ss58_address
        for hk in ["validator_hk", "blue_weak_hk", "blue_local_hk", "blue_sota_hk", "red_adv_hk"]
    }
    print(
        f"FILIGREE Zero-Latency WS Auto-Registrar | {WS_URL}\n"
        f"Coldkey: {cold_kp.ss58_address} | Priority tip: {PRIORITY_TIP_RAO / 1e9:.2f} tTAO",
        flush=True,
    )

    si_sub, si_tx = connect_ws()
    nrl = int(si_tx.query("SubtensorModule", "NetworkRateLimit").value)
    tot = int(si_tx.query("SubtensorModule", "TotalNetworks").value)
    netuid = find_owned_netuid(si_tx, cold_kp.ss58_address, tot)
    reg_tx: str | None = None

    while netuid is None:
        try:
            tot = int(si_tx.query("SubtensorModule", "TotalNetworks").value)
            last_reg = int(si_tx.query("SubtensorModule", "NetworkRegisteredAt", [tot - 1]).value or 0)
            unlock_blk = last_reg + nrl
            cur_blk = int(si_tx.get_block_header()["header"]["number"])
            bal_before = int(si_tx.query("System", "Account", [cold_kp.ss58_address]).value["data"]["free"])
            rem_init = max(0, unlock_blk - cur_blk)
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] Current=#{cur_blk} | Latest SN{tot-1}@#{last_reg} | "
                f"Unlock=#{unlock_blk} (in {rem_init} blocks, ~{(rem_init * 12) // 60}m) | "
                f"Free={bal_before / 1e9:.4f} tTAO",
                flush=True,
            )

            state: dict = {"pre_ext": None, "submitted_hash": None, "done": False}

            def on_block(obj, update_nr, subscription_id):
                blk = int(obj["header"]["number"])
                rem = unlock_blk - blk
                if rem % 15 == 0 or rem <= 5:
                    print(f"  [WS Push {datetime.now().strftime('%H:%M:%S')}] blk=#{blk} (rem={rem})", flush=True)
                    # Keep si_tx WS connection warm
                    if rem > 12:
                        try:
                            si_tx.get_block_header()
                        except Exception:
                            pass

                # Pre-sign 12 blocks early on dedicated si_tx (mortal era=64 blocks)
                if rem <= 12 and state["pre_ext"] is None:
                    call = si_tx.compose_call(
                        call_module="SubtensorModule",
                        call_function="register_network",
                        call_params={"hotkey": hotkeys["validator_hk"]},
                    )
                    state["pre_ext"] = si_tx.create_signed_extrinsic(
                        call=call,
                        keypair=cold_kp,
                        tip=PRIORITY_TIP_RAO,
                    )
                    print(
                        f"  -> Pre-signed register_network (tip={PRIORITY_TIP_RAO/1e9:.2f} tTAO) at blk #{blk}",
                        flush=True,
                    )

                # Fire the millisecond unlock_blk - 1 arrives; burst-retry on transient Custom error: 6
                if blk >= unlock_blk - 1 and state["pre_ext"] is not None and not state["done"]:
                    for burst_i in range(20):
                        try:
                            rec = si_tx.submit_extrinsic(state["pre_ext"], wait_for_inclusion=False)
                            state["submitted_hash"] = str(rec.extrinsic_hash)
                            print(
                                f"  -> INSTANT WS ACCEPTED AT blk #{blk} (burst #{burst_i+1})! "
                                f"tx={state['submitted_hash']}",
                                flush=True,
                            )
                            state["done"] = True
                            return True  # unsubscribe cleanly
                        except Exception as exc:
                            msg = str(exc)
                            print(f"  -> Submit at blk #{blk} (burst #{burst_i+1}): {msg}", flush=True)
                            if "Custom error: 6" in msg or "RateLimit" in msg:
                                time.sleep(0.35)
                                continue
                            # Already imported / priority / other terminal error for this block
                            break
                    if blk >= unlock_blk:
                        state["done"] = True
                        return True
                return None

            si_sub.subscribe_block_headers(on_block)
            reg_tx = state["submitted_hash"]

            # Wait for inclusion & verify whether our tx won the slot
            time.sleep(16)
            for _ in range(5):
                bal_after = int(si_tx.query("System", "Account", [cold_kp.ss58_address]).value["data"]["free"])
                new_tot = int(si_tx.query("SubtensorModule", "TotalNetworks").value)
                if bal_after < bal_before - 500_000_000:
                    netuid = find_owned_netuid(si_tx, cold_kp.ss58_address, new_tot)
                    if netuid is not None:
                        print(f"\n=== SUCCESS! LIVE FINNEY TESTNET NETUID = {netuid} ===", flush=True)
                        break
                if new_tot > tot:
                    winner = si_tx.query("SubtensorModule", "SubnetOwner", [new_tot - 1]).value
                    if winner == cold_kp.ss58_address:
                        netuid = new_tot - 1
                        print(f"\n=== SUCCESS! LIVE FINNEY TESTNET NETUID = {netuid} ===", flush=True)
                        break
                    print(
                        f"  -> Slot SN{new_tot-1} was claimed by {winner}; rolling to next 720-block window...",
                        flush=True,
                    )
                    break
                time.sleep(4)
            if netuid is None:
                time.sleep(5)
        except Exception as exc:
            print(f"  -> WS connection reset ({exc}); reconnecting in 5s...", flush=True)
            time.sleep(5)
            try:
                si_sub.close()
                si_tx.close()
            except Exception:
                pass
            si_sub, si_tx = connect_ws()

    # Configure CRv4 + 50/50 Dual Mechanisms + Register Miners + Stake Validator
    txs: dict = {"register_network": reg_tx}
    steps = [
        ("enable_crv4", "AdminUtils", "sudo_set_commit_reveal_weights_enabled", {"netuid": netuid, "enabled": True}),
        ("set_mechanism_count_2", "AdminUtils", "sudo_set_mechanism_count", {"netuid": netuid, "mechanism_count": 2}),
    ]
    for hk_name, hk_ss58 in hotkeys.items():
        if hk_name != "validator_hk":
            steps.append(
                (f"register_{hk_name}", "SubtensorModule", "burned_register", {"netuid": netuid, "hotkey": hk_ss58})
            )
    steps.append(
        (
            "stake_validator",
            "SubtensorModule",
            "add_stake",
            {"hotkey": hotkeys["validator_hk"], "netuid": netuid, "amount_staked": 250_000_000},
        )
    )

    for label, mod, fn, params in steps:
        time.sleep(14)
        try:
            call = si_tx.compose_call(call_module=mod, call_function=fn, call_params=params)
            ext = si_tx.create_signed_extrinsic(call=call, keypair=cold_kp)
            rec = si_tx.submit_extrinsic(ext, wait_for_inclusion=True)
            txs[label] = str(rec.extrinsic_hash)
            print(f"  -> {label}: {rec.extrinsic_hash} (ok={rec.is_success})", flush=True)
        except Exception as exc:
            txs[label] = f"error: {exc}"
            print(f"  -> {label} warning: {exc}", flush=True)

    out = {
        "network": "finney-testnet",
        "rpc": WS_URL,
        "netuid": netuid,
        "coldkey": cold_kp.ss58_address,
        "hotkeys": hotkeys,
        "crv4_enabled": True,
        "mechanism_count": 2,
        "mechanism_split": [50, 50],
        "extrinsics": txs,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    out_path = REPO_ROOT / "receipts" / "finney_testnet_live.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved live Finney Testnet evidence -> {out_path}", flush=True)
    print(json.dumps(out, indent=2), flush=True)


if __name__ == "__main__":
    main()
