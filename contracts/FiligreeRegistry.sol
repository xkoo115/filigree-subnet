// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title FiligreeRegistry — C2PA Soft-Binding On-Chain Provenance Registry
/// @notice Maps 64-bit invisible watermark payload IDs to immutable creator/content provenance anchors
///         on Bittensor Subtensor EVM (Chain ID 945 testnet / 964 mainnet).
contract FiligreeRegistry {
    struct ProvenanceRecord {
        address issuer;          // Creator / newsroom / platform public address
        bytes32 contentHash;     // SHA-256 digest of the original authentic image
        bytes32 decoderHash;     // SHA-256 digest of the Blue Team open ONNX/stateless decoder bundle
        string  c2paManifestUri; // IPFS / HTTPS URI to full C2PA Content Credentials manifest
        uint64  anchoredAt;      // Immutable block timestamp of anchoring
    }

    /// @notice Key: 64-bit invisible watermark soft-binding pointer embedded into pixels
    mapping(uint64 => ProvenanceRecord) public records;

    uint256 public totalAnchored;

    event ProvenanceAnchored(
        uint64 indexed payloadId,
        address indexed issuer,
        bytes32 contentHash,
        bytes32 decoderHash,
        string c2paManifestUri
    );

    /// @notice Anchor a new 64-bit watermark payload ID to its C2PA provenance record.
    function anchor(
        uint64 payloadId,
        bytes32 contentHash,
        bytes32 decoderHash,
        string calldata c2paManifestUri
    ) external {
        require(records[payloadId].anchoredAt == 0, "Payload ID already anchored");
        require(contentHash != bytes32(0), "Empty contentHash");
        require(decoderHash != bytes32(0), "Empty decoderHash");

        records[payloadId] = ProvenanceRecord({
            issuer: msg.sender,
            contentHash: contentHash,
            decoderHash: decoderHash,
            c2paManifestUri: c2paManifestUri,
            anchoredAt: uint64(block.timestamp)
        });
        unchecked {
            totalAnchored += 1;
        }
        emit ProvenanceAnchored(payloadId, msg.sender, contentHash, decoderHash, c2paManifestUri);
    }

    /// @notice Retrieve the provenance record for a recovered 64-bit payload ID.
    function verify(uint64 payloadId) external view returns (ProvenanceRecord memory) {
        return records[payloadId];
    }

    /// @notice Check whether a 64-bit payload ID is anchored on-chain.
    function isAnchored(uint64 payloadId) external view returns (bool) {
        return records[payloadId].anchoredAt != 0;
    }
}
