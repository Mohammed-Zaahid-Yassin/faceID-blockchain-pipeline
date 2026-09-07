"""
Module 3: Blockchain Attestation
Writes tamper-evident records to:
  - Ethereum testnets (Sepolia) via web3.py + free RPC endpoints
  - A local SQLite ledger (always available, no wallet needed)
  - Generates verifiable Merkle proofs for any record

The blockchain record contains ONLY hashes — no raw image data,
no personal information, no identifiers beyond what you explicitly provide.

Supported backends:
  1. local   — SQLite ledger with Merkle tree (offline, instant)
  2. sepolia — Ethereum Sepolia testnet (requires .env wallet config)
"""

import hashlib
import hmac
import json
import os
import sqlite3
import struct
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional


DB_PATH = Path(__file__).parent.parent / "trustchain.db"


# ── Data Model ────────────────────────────────────────────────────────────────

@dataclass
class AttestationRecord:
    record_type: str          # "face_identity" | "ownership" | "authenticity"
    content_hash: str         # SHA256 of the original image bytes
    face_fingerprint: str     # Composite face encoding hash (or "none")
    authenticity_score: int   # 0-100 from deepfake module (or -1 if not run)
    verdict: str              # Human-readable verdict
    timestamp: int            # Unix timestamp
    owner_label: str          # User-provided label (name, handle, etc.)
    metadata_json: str        # Arbitrary JSON metadata

    def to_leaf_hash(self) -> str:
        """Deterministic leaf hash for Merkle tree inclusion."""
        canonical = json.dumps({
            "record_type": self.record_type,
            "content_hash": self.content_hash,
            "face_fingerprint": self.face_fingerprint,
            "authenticity_score": self.authenticity_score,
            "timestamp": self.timestamp,
            "owner_label": self.owner_label,
        }, sort_keys=True)
        return hashlib.sha256(canonical.encode()).hexdigest()


# ── Local SQLite Ledger ───────────────────────────────────────────────────────

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS attestations (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            record_type TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            face_fingerprint TEXT,
            authenticity_score INTEGER,
            verdict     TEXT,
            timestamp   INTEGER NOT NULL,
            owner_label TEXT,
            metadata_json TEXT,
            leaf_hash   TEXT NOT NULL UNIQUE,
            merkle_root TEXT,
            block_index INTEGER,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS merkle_blocks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            block_index INTEGER NOT NULL,
            merkle_root TEXT NOT NULL,
            prev_root   TEXT,
            record_ids  TEXT NOT NULL,
            timestamp   INTEGER NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def merkle_root(leaf_hashes: list[str]) -> str:
    """Standard binary Merkle tree root computation."""
    if not leaf_hashes:
        return hashlib.sha256(b"empty").hexdigest()
    nodes = [hashlib.sha256(h.encode()).hexdigest() for h in leaf_hashes]
    while len(nodes) > 1:
        if len(nodes) % 2 == 1:
            nodes.append(nodes[-1])  # duplicate last node
        nodes = [
            hashlib.sha256((nodes[i] + nodes[i + 1]).encode()).hexdigest()
            for i in range(0, len(nodes), 2)
        ]
    return nodes[0]


def merkle_proof(leaf_hashes: list[str], target_index: int) -> list[dict]:
    """Generate Merkle inclusion proof for a specific leaf."""
    if not leaf_hashes:
        return []
    nodes = [hashlib.sha256(h.encode()).hexdigest() for h in leaf_hashes]
    proof = []
    idx = target_index
    while len(nodes) > 1:
        if len(nodes) % 2 == 1:
            nodes.append(nodes[-1])
        sibling_idx = idx ^ 1  # XOR to get sibling
        direction = "right" if idx % 2 == 0 else "left"
        proof.append({"hash": nodes[sibling_idx], "direction": direction})
        nodes = [
            hashlib.sha256((nodes[i] + nodes[i + 1]).encode()).hexdigest()
            for i in range(0, len(nodes), 2)
        ]
        idx //= 2
    return proof


def write_local(record: AttestationRecord) -> dict:
    """Write record to SQLite ledger, compute Merkle root over all records."""
    init_db()
    leaf = record.to_leaf_hash()

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Insert record
    c.execute("""
        INSERT OR IGNORE INTO attestations
        (record_type, content_hash, face_fingerprint, authenticity_score,
         verdict, timestamp, owner_label, metadata_json, leaf_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        record.record_type, record.content_hash, record.face_fingerprint,
        record.authenticity_score, record.verdict, record.timestamp,
        record.owner_label, record.metadata_json, leaf
    ))
    record_id = c.lastrowid

    # Recompute Merkle root over ALL records
    c.execute("SELECT leaf_hash FROM attestations ORDER BY id")
    all_leaves = [row[0] for row in c.fetchall()]
    root = merkle_root(all_leaves)

    # Determine target index for proof
    target_idx = all_leaves.index(leaf)
    proof = merkle_proof(all_leaves, target_idx)

    # Get previous root
    c.execute("SELECT merkle_root FROM merkle_blocks ORDER BY id DESC LIMIT 1")
    prev = c.fetchone()
    prev_root = prev[0] if prev else None

    # Write new Merkle block
    c.execute("SELECT MAX(block_index) FROM merkle_blocks")
    max_block = c.fetchone()[0]
    block_index = (max_block or 0) + 1

    c.execute("""
        INSERT INTO merkle_blocks (block_index, merkle_root, prev_root, record_ids, timestamp)
        VALUES (?, ?, ?, ?, ?)
    """, (block_index, root, prev_root, json.dumps([record_id]), record.timestamp))

    # Update record with root + block
    c.execute("""
        UPDATE attestations SET merkle_root=?, block_index=? WHERE id=?
    """, (root, block_index, record_id))

    conn.commit()
    conn.close()

    return {
        "backend": "local_sqlite",
        "record_id": record_id,
        "leaf_hash": leaf,
        "merkle_root": root,
        "prev_merkle_root": prev_root,
        "block_index": block_index,
        "merkle_proof": proof,
        "total_records": len(all_leaves),
        "verification_url": None,
        "note": "Local tamper-evident ledger. Root hash can be anchored to any public chain.",
    }


# ── Ethereum Sepolia Backend ──────────────────────────────────────────────────

def write_ethereum(record: AttestationRecord, rpc_url: str, private_key: str) -> dict:
    """
    Write Merkle root + leaf hash to Ethereum Sepolia testnet.
    Uses OP_RETURN-style data embedding: encodes the leaf hash in
    the transaction calldata (no smart contract needed).
    Free Sepolia ETH: https://sepoliafaucet.com
    """
    try:
        from web3 import Web3
        from web3.exceptions import Web3Exception
    except ImportError:
        return {"error": "web3 not installed. Run: pip install web3"}

    w3 = Web3(Web3.HTTPProvider(rpc_url))
    if not w3.is_connected():
        return {"error": f"Cannot connect to RPC: {rpc_url}"}

    account = w3.eth.account.from_key(private_key)
    leaf = record.to_leaf_hash()

    # Encode leaf hash as calldata (32 bytes)
    data = bytes.fromhex(leaf)

    nonce = w3.eth.get_transaction_count(account.address)
    gas_price = w3.eth.gas_price

    tx = {
        "to": account.address,  # self-send; data is the payload
        "value": 0,
        "gas": 21000 + len(data) * 68,
        "gasPrice": gas_price,
        "nonce": nonce,
        "data": data,
        "chainId": 11155111,  # Sepolia
    }

    signed = account.sign_transaction(tx)
    tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

    return {
        "backend": "ethereum_sepolia",
        "tx_hash": tx_hash.hex(),
        "block_number": receipt["blockNumber"],
        "from_address": account.address,
        "leaf_hash": leaf,
        "gas_used": receipt["gasUsed"],
        "verification_url": f"https://sepolia.etherscan.io/tx/{tx_hash.hex()}",
        "status": "success" if receipt["status"] == 1 else "failed",
    }


# ── Verification ──────────────────────────────────────────────────────────────

def verify_record(leaf_hash: str) -> dict:
    """Look up a record by leaf hash and verify its Merkle inclusion."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("""
        SELECT id, record_type, content_hash, face_fingerprint,
               authenticity_score, verdict, timestamp, owner_label,
               merkle_root, block_index, leaf_hash
        FROM attestations WHERE leaf_hash = ?
    """, (leaf_hash,))
    row = c.fetchone()

    if not row:
        conn.close()
        return {"found": False, "leaf_hash": leaf_hash}

    record_id = row[0]
    block_index = row[9]

    # Recompute root from ALL current leaves (the authoritative state)
    c.execute("SELECT leaf_hash FROM attestations ORDER BY id")
    all_leaves = [r[0] for r in c.fetchall()]
    computed_root = merkle_root(all_leaves)

    # Get the latest stored root from merkle_blocks (always up to date)
    c.execute("SELECT merkle_root FROM merkle_blocks ORDER BY id DESC LIMIT 1")
    latest_block = c.fetchone()
    latest_stored_root = latest_block[0] if latest_block else None

    target_idx = all_leaves.index(leaf_hash)
    proof = merkle_proof(all_leaves, target_idx)

    conn.close()

    # Integrity holds if the live recomputed root matches the latest stored root
    # This correctly handles records added after this one was written
    root_matches = (latest_stored_root is not None) and (computed_root == latest_stored_root)

    return {
        "found": True,
        "leaf_hash": leaf_hash,
        "record_id": record_id,
        "record_type": row[1],
        "content_hash": row[2],
        "verdict": row[5],
        "timestamp": row[6],
        "owner_label": row[7],
        "block_index": block_index,
        "stored_merkle_root": latest_stored_root,
        "computed_merkle_root": computed_root,
        "integrity_valid": root_matches,
        "merkle_proof": proof,
        "tampered": not root_matches,
    }


def list_records(limit: int = 20) -> list[dict]:
    """List recent attestation records."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        SELECT id, record_type, content_hash, verdict, timestamp,
               owner_label, leaf_hash, block_index
        FROM attestations ORDER BY id DESC LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return [
        {
            "id": r[0], "record_type": r[1], "content_hash": r[2][:16] + "...",
            "verdict": r[3], "timestamp": r[4], "owner_label": r[5],
            "leaf_hash": r[6][:16] + "...", "block_index": r[7],
        }
        for r in rows
    ]


# ── Unified Write API ─────────────────────────────────────────────────────────

def attest(
    record: AttestationRecord,
    backend: str = "local",
    eth_rpc: Optional[str] = None,
    eth_key: Optional[str] = None,
) -> dict:
    """Write an attestation record to the chosen backend."""
    if backend == "sepolia":
        rpc = eth_rpc or os.getenv("ETH_RPC_URL", "https://rpc.sepolia.org")
        key = eth_key or os.getenv("ETH_PRIVATE_KEY")
        if not key:
            return {"error": "ETH_PRIVATE_KEY not set. See .env.example"}
        eth_result = write_ethereum(record, rpc, key)
        local_result = write_local(record)
        return {"local": local_result, "ethereum": eth_result}
    else:
        return {"local": write_local(record)}


if __name__ == "__main__":
    import sys

    # Demo: write a test record
    rec = AttestationRecord(
        record_type="ownership",
        content_hash="a" * 64,
        face_fingerprint="b" * 64,
        authenticity_score=85,
        verdict="LIKELY AUTHENTIC",
        timestamp=int(time.time()),
        owner_label="demo_user",
        metadata_json=json.dumps({"note": "test record"}),
    )
    result = attest(rec)
    print(json.dumps(result, indent=2))

    leaf = result["local"]["leaf_hash"]
    print("\nVerification:")
    print(json.dumps(verify_record(leaf), indent=2))
