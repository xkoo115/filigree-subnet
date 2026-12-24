"""Auto-wait & register Filigree subnet on Bittensor Finney Testnet past NetworkRateLimit.

Usage (run in macOS Terminal outside any WebSocket-blocking proxy):
    source ~/.venvs/filigree/bin/activate
    cd /Volumes/userdata/Most/filigree-subnet
    python scripts/register_subnet_auto.py
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import bittensor as bt


def _safe_query(st: bt.Subtensor, storage_name: str, params=None, default=None):
    try:
        sm = bt.storage.SubtensorModule
        item = getattr(sm, storage_name, None)
        if item is None:
            return default
        val = st.query(item, params)
        return val.value if hasattr(val, "value") else val
    except Exception:
        return default


def _latest_subnet_registered_block(st: bt.Subtensor, total_nets: int) -> tuple[int | None, int | None]:
    """Scan the highest few netuids to find the most recently registered subnet block."""
    best_blk = None
    best_uid = None
    start = max(1, total_nets - 15)
    for uid in range(start, total_nets + 10):
        blk = _safe_query(st, "NetworkRegisteredAt", [uid], default=None)
        if isinstance(blk, int) and blk > 0:
            if best_blk is None or blk > best_blk:
                best_blk = blk
                best_uid = uid
    return best_uid, best_blk


def main() -> None:
    p = argparse.ArgumentParser(description="Wait for NetworkRateLimit window and register Filigree subnet")
    p.add_argument("--wallet", default="filigree_owner")
    p.add_argument("--hotkey", default="validator_hk")
    p.add_argument("--network", default="test")
    p.add_argument("--poll-sec", type=float, default=12.0)
    p.add_argument("--out", type=Path, default=Path("receipts/subnet_registration.json"))
    args = p.parse_args()

    wallet = bt.Wallet(name=args.wallet, hotkey=args.hotkey)
    # Note: RegisterSubnet has unbounded pre-execution cost so leave Policy uncapped
    st = bt.Subtensor(args.network)

    print(f"Connected to {args.network} | Coldkey: {wallet.coldkeypub.ss58_address}")
    print(f"Owner Hotkey: {wallet.hotkey.ss58_address}")

    attempt = 0
    while True:
        block = int(st.block)
        net_rl = _safe_query(st, "NetworkRateLimit", default=None)
        total_nets = _safe_query(st, "TotalNetworks", default=None)
        subnet_limit = _safe_query(st, "SubnetLimit", default=None)
        try:
            bal = str(st.read("balance", coldkey_ss58=wallet.coldkeypub.ss58_address))
        except Exception:
            bal = "?"

        last_uid, last_reg_blk = (
            _latest_subnet_registered_block(st, int(total_nets))
            if isinstance(total_nets, int)
            else (None, None)
        )

        print(
            f"[Block #{block}] Balance={bal} | TotalNetworks={total_nets}/{subnet_limit} | "
            f"NetworkRateLimit={net_rl} | LatestSN=#{last_uid}@blk{last_reg_blk}"
        )

        if isinstance(net_rl, int) and isinstance(last_reg_blk, int) and net_rl > 0 and last_reg_blk > 0:
            unlock_block = last_reg_blk + net_rl
            if block < unlock_block:
                rem_blocks = unlock_block - block
                est_sec = rem_blocks * 12
                print(
                    f"  -> Global NetworkRateLimit active: {rem_blocks} blocks left "
                    f"(~{est_sec // 60}m {est_sec % 60}s, unlocks at block #{unlock_block}). Waiting..."
                )
                time.sleep(min(args.poll_sec, max(6.0, est_sec / 2.0)))
                continue

        attempt += 1
        print(f"  -> Window open! Submitting RegisterSubnet (attempt #{attempt})...")
        try:
            res = st.execute(bt.RegisterSubnet(hotkey_ss58=wallet.hotkey.ss58_address), wallet=wallet)
            data = res.data if isinstance(res.data, dict) else {}
            netuid = data.get("netuid", getattr(res, "netuid", None))
            mode = data.get("registration_mode", getattr(res, "registration_mode", None))
            info = {
                "network": args.network,
                "coldkey": wallet.coldkeypub.ss58_address,
                "owner_hotkey": wallet.hotkey.ss58_address,
                "success": bool(res.success),
                "netuid": netuid,
                "registration_mode": str(mode) if mode is not None else None,
                "extrinsic_id": res.extrinsic_id,
                "block_hash": res.block_hash,
                "explorer_url": res.explorer_url,
                "block": block,
                "registered_at": datetime.now(timezone.utc).isoformat(),
                "message": res.message,
                "data": {k: str(v) for k, v in data.items()},
            }
            if not res.success:
                err_txt = f"{res.message} {res.error}"
                if "RateLimit" in err_txt or "rate_limited" in err_txt:
                    print(f"  -> RateLimitExceeded ({res.message}). Retrying in {args.poll_sec:.0f}s...")
                    time.sleep(args.poll_sec)
                    continue
                raise RuntimeError(f"RegisterSubnet failed: {err_txt}")

            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps(info, indent=2), encoding="utf-8")
            print("\n=== SUCCESS! SUBNET REGISTERED ON FINNEY TESTNET ===")
            print(json.dumps(info, indent=2))
            print(f"\nSaved receipt to {args.out}")
            print(f"Next step: bash scripts/bootstrap_testnet.sh configure-subnet {netuid}")
            return
        except bt.BittensorError as exc:
            msg = str(exc)
            if "RateLimit" in msg or "rate_limited" in msg or "RateLimitExceeded" in msg:
                print(f"  -> RateLimitExceeded ({msg.splitlines()[0]}). Retrying in {args.poll_sec:.0f}s...")
                time.sleep(args.poll_sec)
            else:
                print(f"  -> BittensorError: {exc}")
                raise
        except Exception as exc:
            msg = str(exc)
            if "RateLimit" in msg or "rate_limited" in msg:
                print(f"  -> RateLimitExceeded ({msg.splitlines()[0]}). Retrying in {args.poll_sec:.0f}s...")
                time.sleep(args.poll_sec)
            else:
                print(f"  -> Error: {exc}. Retrying in {args.poll_sec:.0f}s...")
                time.sleep(args.poll_sec)


if __name__ == "__main__":
    main()
