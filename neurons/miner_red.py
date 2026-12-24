"""Filigree Red Team Miner (mechid=1) — Usability-Constrained Watermark Breaker Axon."""

from __future__ import annotations

import argparse
import uvicorn

from filigree.attacks import RedFreqPerturbMiner, RedWavesCompositeMiner
from filigree.transport import build_red_miner_app


def main() -> None:
    p = argparse.ArgumentParser(description="Run a Filigree Red Team Miner (mechid=1)")
    p.add_argument("--attack", default="freq", choices=["freq", "waves"])
    p.add_argument("--uid", type=int, default=4)
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8094)
    p.add_argument("--netuid", type=int, default=None)
    p.add_argument("--network", default="test")
    p.add_argument("--wallet.name", dest="wallet_name", default=None)
    p.add_argument("--wallet.hotkey", dest="wallet_hotkey", default=None)
    p.add_argument("--external-ip", default=None, help="Public IP to publish via bt.ServeAxon")
    args = p.parse_args()

    attacker = RedFreqPerturbMiner() if args.attack == "freq" else RedWavesCompositeMiner()
    hotkey_ss58 = f"local-red-{args.uid}"

    if args.wallet_name and args.wallet_hotkey and args.netuid is not None:
        from filigree.chain import FiligreeChainClient

        cc = FiligreeChainClient(
            network=args.network,
            netuid=args.netuid,
            wallet_name=args.wallet_name,
            hotkey_name=args.wallet_hotkey,
        )
        hotkey_ss58 = cc.wallet.hotkey.ss58_address
        if args.external_ip:
            axon_res = cc.serve_axon(args.external_ip, args.port)
            print(f"[Red Miner] Served axon on-chain: {axon_res}")

    app = build_red_miner_app(attacker, miner_uid=args.uid, hotkey_ss58=hotkey_ss58)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
