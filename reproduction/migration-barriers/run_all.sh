#!/usr/bin/env bash
# End-to-end reproduction (CPU).  Data are downloaded to data/, results to results/.
set -euo pipefail
cd "$(dirname "$0")"

python src/download_data.py
python src/dataset_checks.py
python src/evaluate_released_models.py --models MODEL-3 --batch-size 16
python src/evaluate_released_models.py \
    --models MODEL-4 MODEL-1-CC MODEL-2 --train-limit 64 --batch-size 8 \
    --out released_model_metrics_others.json
python src/evaluate_scratch.py
python src/classical_ml.py
python src/make_figures.py
python src/make_report.py
