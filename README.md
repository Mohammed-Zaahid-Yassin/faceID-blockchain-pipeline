# FaceID Blockchain Pipeline

## Overview

The **FaceID Blockchain Pipeline** is a Python-based research and verification pipeline that integrates facial detection, biometric feature extraction, reverse-image OSINT, cryptographic hashing, local data integrity mechanisms, and blockchain-based attestation.

The system is designed as a modular pipeline consisting of three primary components:

1. **Face Detection and Biometrics**
2. **OSINT and Reverse-Image Search**
3. **Blockchain Attestation and Local Ledger**

The pipeline combines computer vision and cryptographic techniques with publicly verifiable blockchain records to provide an auditable workflow for biometric processing and associated OSINT results.

---

---

## Demonstration

A complete demonstration of the project is available on YouTube:

**Demo Video:**
https://youtu.be/F2NSfAibjzM

---

## System Architecture

```text
                         Input Image
                              |
                              v
                  +------------------------+
                  |   YuNet Face Detection |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  |   Face Alignment       |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  |   SFace Embedding      |
                  |   128-D Representation |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  |   SHA-256 Fingerprint  |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  | Temporary Image Hosting|
                  |        ImgBB           |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  | Google Lens via SerpApi|
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  | Visual Match Processing|
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  | SQLite Local Ledger    |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  |    Merkle Tree         |
                  +-----------+------------+
                              |
                              v
                  +------------------------+
                  | Ethereum Sepolia       |
                  | Blockchain Attestation |
                  +------------------------+
```

---

# Module 1: Face Detection and Biometrics

The first module is responsible for detecting faces and generating a numerical representation of the detected facial features.

## Face Detection

The project uses **OpenCV** with the **YuNet** face detector.

YuNet is a lightweight convolutional neural network designed for efficient face detection and is suitable for CPU-based processing environments.

The model used by the project is:

```text
face_detection_yunet_2023mar.onnx
```

The detector identifies facial bounding boxes within the input image.

## Feature Extraction

After detecting a face, the system uses the **SFace** model to generate a facial embedding from the aligned facial region.

The model used is:

```text
face_recognition_sface_2021dec.onnx
```

The resulting representation is a 128-dimensional facial embedding.

The general processing flow is:

```text
Input Image
     |
     v
Face Detection
     |
     v
Face Alignment
     |
     v
SFace Feature Extraction
     |
     v
128-Dimensional Embedding
```

## Cryptographic Fingerprinting

The generated biometric representation is processed using Python's `hashlib` library and the SHA-256 cryptographic hash function.

```text
Facial Embedding
       |
       v
    SHA-256
       |
       v
Cryptographic Fingerprint
```

The resulting fingerprint provides a deterministic cryptographic representation of the processed biometric data without requiring the raw embedding itself to function as the identifier.

---

# Module 2: OSINT and Reverse-Image Search

The second module performs reverse-image analysis using a temporary publicly accessible image URL and an external reverse-image search service.

## Temporary Image Hosting

The cropped facial image is uploaded through the **ImgBB API** to obtain a temporary publicly accessible URL.

```text
Cropped Face
     |
     v
   ImgBB
     |
     v
Temporary Image URL
```

The generated URL is then used for the reverse-image search stage.

## Google Lens Integration

The project uses **SerpApi** to interact with the Google Lens search engine.

```text
Temporary Image URL
        |
        v
      SerpApi
        |
        v
    Google Lens
        |
        v
   Visual Matches
```

## Result Processing

The returned JSON response is processed using Python's standard JSON functionality.

The system examines the `visual_matches` results and can filter relevant results according to specified social-media domains, including:

* LinkedIn
* X
* Instagram

The resulting metadata can subsequently be associated with the corresponding local and blockchain attestation workflow.

---

# Module 3: Blockchain Attestation and Local Ledger

The third module provides data integrity and public attestation through a combination of SQLite and the Ethereum Sepolia Testnet.

## Local Ledger

The project uses SQLite through Python's built-in `sqlite3` module for local data storage.

The local ledger can be used to maintain information associated with:

* Biometric fingerprints
* Search results
* Metadata
* Hash values
* Attestation information

## Merkle Tree

The local ledger is used to construct a tamper-evident Merkle tree.

A simplified representation is:

```text
                       Merkle Root
                       /          \
                      /            \
                  Hash A          Hash B
                  /    \          /    \
                 /      \        /      \
               Hash 1  Hash 2  Hash 3  Hash 4
                 |       |       |       |
                L1      L2      L3      L4
```

Each leaf represents an underlying record or hash.

Changing an underlying record changes its corresponding hash and propagates through the tree, ultimately changing the Merkle root.

This provides a mechanism for detecting modifications to previously recorded data.

---

# Ethereum Attestation

The resulting attestation is anchored to the **Ethereum Sepolia Testnet**.

The project uses `web3.py` to communicate with the Ethereum network, sign transactions, and submit the resulting transaction.

The general workflow is:

```text
Record / Leaf Hash
       |
       v
Transaction Data
       |
       v
     web3.py
       |
       v
Ethereum Sepolia
       |
       v
On-Chain Attestation
```

The transaction calldata contains the relevant hash and associated metadata, allowing the resulting transaction to be independently inspected through a Sepolia-compatible block explorer.

---

# Technology Stack

## Core Language and Environment

* **Programming Language:** Python 3.9+
* **Development Environment:** Windows PowerShell / Visual Studio Code
* **Primary Libraries:** `opencv-python`, `requests`, `web3`, `numpy`, `colorama`

## Face Detection and Biometrics

* **Computer Vision Framework:** OpenCV (`cv2`)
* **Face Detector:** YuNet
* **Face Detection Model:** `face_detection_yunet_2023mar.onnx`
* **Feature Extractor:** SFace
* **Face Recognition Model:** `face_recognition_sface_2021dec.onnx`
* **Cryptographic Hashing:** Python `hashlib`
* **Hash Algorithm:** SHA-256

## OSINT and Reverse Search

* **Temporary Image Hosting:** ImgBB API
* **Reverse-Image Search:** Google Lens
* **Search API:** SerpApi
* **Data Processing:** Python JSON processing

## Ledger and Blockchain

* **Local Database:** SQLite
* **Database Interface:** `sqlite3`
* **Data Integrity:** Merkle Tree
* **Blockchain:** Ethereum Sepolia Testnet
* **Blockchain Interface:** `web3.py`
* **Blockchain Verification:** Sepolia-compatible block explorer

---

# Project Workflow

The complete pipeline can be summarized as follows:

```text
Input Image
    |
    v
Face Detection
    |
    v
Face Alignment
    |
    v
SFace Embedding
    |
    v
SHA-256 Fingerprint
    |
    v
Temporary Image Hosting
    |
    v
Google Lens Search
    |
    v
Visual Match Processing
    |
    v
SQLite Local Ledger
    |
    v
Merkle Tree
    |
    v
Ethereum Sepolia Attestation
```

---

# Installation

## 1. Clone the Repository

```bash
git clone https://github.com/Mohammed-Zaahid-Yassin/faceID-blockchain-pipeline.git
cd faceID-blockchain-pipeline
```

## 2. Create a Virtual Environment

```bash
python -m venv venv
```

### Windows PowerShell

```powershell
.\venv\Scripts\Activate.ps1
```

## 3. Install Dependencies

If the repository contains a `requirements.txt` file:

```bash
pip install -r requirements.txt
```

The primary dependencies include:

```text
opencv-python
requests
web3
numpy
colorama
```

---

# Configuration

The pipeline requires credentials for the external services and blockchain infrastructure used by the project.

Create a local `.env` file containing the required configuration values:

```env
IMGBB_API_KEY=your_imgbb_api_key
SERPAPI_KEY=your_serpapi_key
SEPOLIA_RPC_URL=your_sepolia_rpc_url
WEB3_PRIVATE_KEY=your_private_key
```

The exact configuration required depends on the implementation and execution mode of the project.

## Security Requirement

**Never commit API keys, private keys, RPC credentials, or other secrets to the repository.**

A recommended `.gitignore` configuration includes:

```gitignore
.env
*.key
__pycache__/
*.pyc
venv/
.vscode/
```

If local database files contain sensitive or personal information, they should also be excluded from version control.

---

# Usage

After installing the required dependencies and configuring the necessary environment variables, execute the project's designated Python entry point.

For example:

```bash
python main.py
```

Replace `main.py` with the appropriate entry-point file if the repository uses a different filename.

The pipeline then executes the configured processing stages:

```text
Image Input
    |
    v
Face Detection
    |
    v
Biometric Feature Extraction
    |
    v
Cryptographic Fingerprinting
    |
    v
Reverse-Image Search
    |
    v
OSINT Result Processing
    |
    v
Local Ledger
    |
    v
Merkle Tree
    |
    v
Blockchain Attestation
```

---

# Blockchain Verification

After an attestation transaction has been submitted to the Ethereum Sepolia Testnet, the transaction hash can be used to independently inspect the transaction and its associated calldata through a Sepolia-compatible blockchain explorer.

Example:

```text
Transaction Hash:

0xYOUR_TRANSACTION_HASH
```

The transaction provides a public blockchain record associated with the attestation generated by the pipeline.

---

# Security and Privacy Considerations

This project processes biometric representations and publicly accessible information. Appropriate security and privacy practices should therefore be maintained throughout its use.

* API credentials must not be committed to the repository.
* Ethereum private keys must not be committed to the repository.
* Raw biometric information should not be retained unnecessarily.
* Sensitive database files should not be published without appropriate sanitization.
* Temporary image URLs should be treated as sensitive information and retained only when necessary.
* Test wallets should be used when interacting with the Sepolia Testnet.
* The system should only be operated with appropriate authorization.
* Results obtained through reverse-image search should not automatically be treated as proof of identity.
* Blockchain attestation provides integrity and provenance for recorded information; it does not independently establish the truth or authenticity of an external identity claim.

---

# Limitations

The system depends on several external components and therefore has practical limitations.

* Face detection and feature extraction performance can vary depending on image quality, lighting, pose, and facial visibility.
* Reverse-image search results depend on the capabilities and availability of the underlying search engine.
* External API availability and rate limits can affect execution.
* Social-media search results may be incomplete or inaccurate.
* A visual match does not necessarily establish that two images depict the same individual.
* Blockchain transactions provide an immutable public record, but the validity of the underlying input data remains dependent on the source and processing methodology.

---

# Future Development

Potential future improvements include:

* Web-based user interface
* Improved biometric verification and threshold calibration
* Privacy-preserving biometric processing
* Automated Merkle proof generation
* Smart-contract-based attestations
* Dedicated blockchain verification dashboard
* Decentralized evidence storage
* Improved duplicate-match handling
* Additional OSINT data sources
* Automated transaction verification
* Comprehensive unit and integration testing
* Containerized deployment
* Improved logging and audit functionality

---

# Demonstration

A complete project demonstration is available at:

https://youtu.be/F2NSfAibjzM

---

# Author

**Mohammed Zaahid Yassin**

GitHub:
https://github.com/Mohammed-Zaahid-Yassin

Project Repository:
https://github.com/Mohammed-Zaahid-Yassin/faceID-blockchain-pipeline

---

# Disclaimer

This project is intended for educational, research, and authorized security and OSINT purposes.

Facial recognition, biometric processing, and reverse-image search may involve sensitive personal information. Users are responsible for complying with applicable laws, privacy requirements, platform policies, and obtaining appropriate authorization before processing biometric information or conducting investigations.

The presence of a visual or social-media match does not, by itself, establish the identity, ownership, authenticity, or legitimacy of an individual or account.

The blockchain component is intended to provide data integrity and verifiable attestation of recorded information. It does not independently validate the accuracy or authenticity of the underlying data.

---

# License

If this project is intended to be open source, add the appropriate license to the repository and reference it here.

For example:

```text
This project is licensed under the MIT License.
```

Do not add a license statement unless the corresponding `LICENSE` file has actually been added to the repository.
