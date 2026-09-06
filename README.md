# TrustChain

**Face encoding · Content authenticity detection · Blockchain attestation**

A three-module pipeline that lets you register an image ownership claim with a tamper-evident record. Every claim is stored in a local Merkle-tree ledger and optionally anchored to the Ethereum Sepolia testnet.

---

## What it does

| Module | Input | Output |
|--------|-------|--------|
| **1 — Face Encoding** | Any image | Multi-hash face fingerprint (pHash, dHash, wHash, SHA256, composite) |
| **2 — Authenticity** | Any image | 0–100 authenticity score with ELA, noise, frequency, EXIF analysis |
| **3 — Blockchain** | Hashes from M1 + M2 | Merkle-tree record in SQLite + optional Ethereum Sepolia TX |

No raw image data ever leaves your machine. Only hashes are written to the ledger.

---

## Quick start

```bash
# 1. Clone
git clone https://github.com/YOUR_USERNAME/trustchain
cd trustchain

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the demo (generates a synthetic face, runs all 3 modules)
python src/pipeline.py demo
```

---

## Commands

### Register an image
```bash
python src/pipeline.py register <image_path> [owner_label] [local|sepolia]
```

Examples:
```bash
python src/pipeline.py register photo.jpg
python src/pipeline.py register photo.jpg harshith local
python src/pipeline.py register photo.jpg harshith sepolia   # needs .env
```

Output: a **leaf hash** — your tamper-evident receipt.

---

### Verify a record
```bash
python src/pipeline.py verify <leaf_hash>
```

Recomputes the Merkle root from all records and confirms the stored root matches.
If they differ, the ledger has been tampered with.

---

### Compare two images
```bash
python src/pipeline.py compare <image_a> <image_b>
```

Reports Hamming distance between face fingerprints and a similarity percentage.

---

### List all records
```bash
python src/pipeline.py list
```

---

### Run demo (no image needed)
```bash
python src/pipeline.py demo
```

Generates a synthetic face image and runs the full pipeline on it.

---

## Ethereum Sepolia (optional)

1. Copy `.env.example` to `.env`
2. Get a free Sepolia wallet private key (throwaway — never use a mainnet key)
3. Get free testnet ETH from [sepoliafaucet.com](https://sepoliafaucet.com)
4. Fill in `ETH_RPC_URL` and `ETH_PRIVATE_KEY` in `.env`
5. Run with `sepolia` backend:
   ```bash
   python src/pipeline.py register photo.jpg myname sepolia
   ```
6. Verify on Etherscan: `https://sepolia.etherscan.io/tx/<TX_HASH>`

The leaf hash is embedded in the transaction calldata — no smart contract needed.
Each write costs ~0.000042 Sepolia ETH (free testnet tokens).

---

## HTML Demo UI

Open `demo/index.html` in any browser — no server required.

- Drag-and-drop image upload
- Runs all three modules in the browser (JS mirrors the Python logic exactly)
- Live Merkle-tree visualisation
- Built-in verify tool — paste any leaf hash to check inclusion

---

## Project structure

```
trustchain/
├── src/
│   ├── pipeline.py          ← Main CLI orchestrator (Person B)
│   ├── blockchain_module.py ← Module 3: SQLite ledger + Ethereum (Person B)
│   ├── face_module.py       ← Module 1: Face detection + encoding (Person A)
│   └── deepfake_module.py   ← Module 2: Authenticity analysis (Person A)
├── demo/
│   └── index.html           ← Browser demo UI (Person B)
├── trustchain.db            ← Auto-created SQLite ledger (gitignored)
├── requirements.txt
├── .env.example
└── README.md
```

---

## How the Merkle tree works

Every time a record is written:

1. A **leaf hash** is computed: `SHA256(canonical_json(record_fields))`
2. All existing leaf hashes + the new one are assembled into a **binary Merkle tree**
3. The **Merkle root** is stored alongside the record
4. A **Merkle proof** (sibling hashes along the path to root) is returned

To verify any record later:
- Recompute the Merkle root from all current leaves
- Compare against the stored root
- Any tampering (deleted record, modified field) changes the root → detected

```
        ROOT
       /    \
    H(A,B)  H(C,C)
    /  \      |
   A    B     C      ← leaf hashes
```

---

## Which blockchain

**Local (default):** SQLite ledger with a Merkle tree. Tamper-evident but trust-local.
The root hash can be manually anchored to any public chain at any time.

**Sepolia:** Ethereum testnet (chain ID 11155111). The leaf hash is embedded in
transaction calldata. Verifiable forever on Etherscan. Costs zero real money.

Mainnet support is a one-line change (`chainId: 1`), but mainnet gas costs real ETH.

---

## Known limitations

| Limitation | Detail |
|------------|--------|
| Face detection accuracy | Uses edge-density heuristics, not dlib/CNN. Works best on clear, well-lit, forward-facing faces. |
| Deepfake detection | Statistical signals only (ELA, noise, frequency). Not a trained classifier — high false-positive rate on low-quality photos. |
| Local ledger trust | SQLite is tamper-evident but not decentralised. Anyone with DB file access can delete it. Use Sepolia backend for stronger guarantees. |
| Sepolia impermanence | Sepolia is a testnet and may eventually be deprecated. For long-term records, use mainnet or IPFS anchoring. |
| No face recognition | Module 1 generates a fingerprint but does not identify people. Two fingerprints from different people may have low Hamming distance on non-face images. |
| Single-file DB | `trustchain.db` is not replicated. Back it up if you care about the records. |

---

## Division of work

**Person A** — Modules 1 & 2: `face_module.py`, `deepfake_module.py`, test image set, detection tuning

**Person B** — Module 3 + integration: `blockchain_module.py`, `pipeline.py`, `demo/index.html`, `requirements.txt`, `.env.example`, `README.md`

---

## License

MIT
