#!/usr/bin/env bash
# Run one proof-of-concept script on an EDEN A100 node, from the repository root.
# Usage: sbatch [--time=HH:MM:SS] [--job-name=NAME] scripts/eden.sbatch SCRIPT [ARGS...]
# e.g. sbatch --job-name=mmlw-eng scripts/eden.sbatch poc_dense.py mmlw data/raw eng \
#   --results data/processed/results.csv
# Models come from the HF cache filled on the login node; compute nodes stay offline.
#SBATCH --partition=short
#SBATCH --account=22-stud-2627-z
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --job-name=poc
#SBATCH --output=slurm_logs/%x-%j.log
set -euo pipefail
export HF_HUB_OFFLINE=1
# No srun: it is missing or older than the cluster config on the dgx nodes.
.venv/bin/python "scripts/$1" "${@:2}"
