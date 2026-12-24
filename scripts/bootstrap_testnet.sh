#!/usr/bin/env bash
# Filigree Bittensor v11 Finney Testnet Bootstrap Script
# ------------------------------------------------------
# Prerequisites:
#   1. Activate the Python environment with bittensor >= 11.3 installed (provides `btcli`).
#   2. Fund your `filigree_owner` coldkey with free Finney Testnet tTAO via Bittensor Discord (#testnet-faucet).
#
# Usage:
#   bash scripts/bootstrap_testnet.sh init-wallets
#   bash scripts/bootstrap_testnet.sh deploy-subnet <NETUID_AFTER_CREATE>

set -euo pipefail

WALLET_NAME="${WALLET_NAME:-filigree_owner}"
NETWORK="${NETWORK:-test}"

cmd="${1:-help}"

case "$cmd" in
  init-wallets)
    echo "==> Creating coldkey & 5 hotkeys (validator + 3 blue + 1 red)..."
    btcli wallet create --wallet "$WALLET_NAME" --wallet-hotkey validator_hk --no-password
    btcli wallet new-hotkey --wallet "$WALLET_NAME" --wallet-hotkey blue_weak_hk
    btcli wallet new-hotkey --wallet "$WALLET_NAME" --wallet-hotkey blue_local_hk
    btcli wallet new-hotkey --wallet "$WALLET_NAME" --wallet-hotkey blue_sota_hk
    btcli wallet new-hotkey --wallet "$WALLET_NAME" --wallet-hotkey red_adv_hk
    echo "==> Wallet addresses (copy coldkey SS58 to Bittensor Discord #testnet-faucet):"
    btcli wallet list --wallet "$WALLET_NAME"
    ;;

  create-subnet)
    echo "==> Checking Finney Testnet balance..."
    btcli wallet balance --wallet "$WALLET_NAME" --network "$NETWORK"
    echo "==> Registering new subnet on Finney Testnet..."
    btcli subnets create --wallet "$WALLET_NAME" --wallet-hotkey validator_hk --network "$NETWORK"
    echo "==> Save the returned NETUID and extrinsic hash, then run:"
    echo "    bash scripts/bootstrap_testnet.sh configure-subnet <NETUID>"
    ;;

  configure-subnet)
    NETUID="${2:?Usage: $0 configure-subnet <NETUID>}"
    echo "==> Enabling CRv4 timelocked commit-reveal weights & 50/50 dual mechanisms on NetUID $NETUID..."
    btcli sudo set --netuid "$NETUID" --param commit_reveal_weights_enabled --value true --wallet "$WALLET_NAME" --network "$NETWORK"
    python3 - "$NETUID" "$WALLET_NAME" "$NETWORK" <<'PY'
import sys, bittensor as bt
netuid, wname, net = int(sys.argv[1]), sys.argv[2], sys.argv[3]
st = bt.Subtensor(net)
w = bt.Wallet(name=wname, hotkey="validator_hk")
print("Setting mechanism_count = 2 (mechid 0=Blue, mechid 1=Red)...")
r = st.execute(bt.SetMechanismCount(netuid=netuid, mechanism_count=2), wallet=w)
print("SetMechanismCount result:", r)
PY
    echo "==> Registering validator & 4 demonstration miners on NetUID $NETUID..."
    for hk in validator_hk blue_weak_hk blue_local_hk blue_sota_hk red_adv_hk; do
      btcli subnets register --netuid "$NETUID" --wallet "$WALLET_NAME" --wallet-hotkey "$hk" --network "$NETWORK"
    done
    STAKE_AMOUNT="${STAKE_AMOUNT:-0.25}"
    echo "==> Staking ${STAKE_AMOUNT} tTAO to validator_hk for weight-setting permit..."
    btcli stake add --netuid "$NETUID" --wallet "$WALLET_NAME" --wallet-hotkey validator_hk --amount "$STAKE_AMOUNT" --network "$NETWORK"
    echo "==> Done! Verify hyperparameters:"
    btcli sudo get --netuid "$NETUID" --network "$NETWORK"
    ;;

  *)
    echo "Filigree Testnet Bootstrap (Bittensor v11)"
    echo "  $0 init-wallets"
    echo "  $0 create-subnet"
    echo "  $0 configure-subnet <NETUID>"
    ;;
esac
