"""Filigree Blue Team Miner (mechid=0) — Watermark Maker Axon."""

from __future__ import annotations

import argparse
import uvicorn

from filigree.transport import build_blue_miner_app
from filigree.watermarkers import create_watermarker


def main() -> None:
    p = argparse.ArgumentParser(description="Run a Filigree Blue Team Miner (mechid=0)")
    p.add_argument("--model", default="filigree_local", choices=["dwtdct", "filigree_local", "trustmark"])
    p.add_argument("--uid", type=int, default=1)
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8091)
    p.add_argument("--netuid", type=int, default=None)
    p.add_argument("--network", default="test")
    p.add_argument("--wallet.name", dest="wallet_name", default=None)
    p.add_argument("--wallet.hotkey", dest="wallet_hotkey", default=None)
    p.add_argument("--external-ip", default=None, help="Public IP to publish via bt.ServeAxon")
    args = p.parse_args()

    wm = create_watermarker(args.model)
    hotkey_ss58 = f"local-blue-{args.uid}"

    if args.wallet_name and args.wallet_hotkey and args.netuid is not None:
        from filigree.chain import FiligreeChainClient

        cc = FiligreeChainClient(
            network=args.network,
            netuid=args.netuid,
            wallet_name=args.wallet_name,
            hotkey_name=args.wallet_hotkey,
        )
        hotkey_ss58 = cc.wallet.hotkey.ss58_address
        commit_res = cc.publish_decoder_commitment(wm.bundle_hash(), mechid=0)
        print(f"[Blue Miner] Committed decoder SHA-256 on-chain: {commit_res}")
        if args.external_ip:
            axon_res = cc.serve_axon(args.external_ip, args.port)
            print(f"[Blue Miner] Served axon on-chain: {axon_res}")

    app = build_blue_miner_app(wm, miner_uid=args.uid, hotkey_ss58=hotkey_ss58)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
