# NEXUS Architecture Overview

## 1. Control Plane
Manages projects, users, experiments, configurations and jobs.

## 2. Compute Plane
Runs model training, inference, evaluation and simulation jobs.

The initial NVIDIA L4 Colab runtime is an experimental compute
environment, not a permanent production server.

## 3. Storage Plane
Stores datasets, experiment metadata, model checkpoints and artifacts.

Google Drive is the initial persistent storage layer.
Future storage adapters must allow migration to object storage.

## Architecture Rule
Compute workers must be replaceable without losing persistent
experiment metadata or artifacts.
