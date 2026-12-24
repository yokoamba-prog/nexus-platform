# ADR-0001: Initial Compute Environment

Date: 2026-12-24

## Decision

Use Google Colab Pro as the initial experimental compute environment.

## Observed Environment

- GPU: NVIDIA L4
- VRAM: 22.03 GB
- CUDA: 13.0
- PyTorch: 2.14.1+cu130
- Python: 3.13.18
- CPU cores: 12
- System RAM: 52.96 GB

## Constraints

GPU allocation and runtime availability may change.
Never assume a fixed GPU model or persistent local disk.

## Storage

Google Drive is used for initial persistence.
A future object storage adapter will support production deployment.
