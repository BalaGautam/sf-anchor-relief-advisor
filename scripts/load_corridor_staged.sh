#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="qwiklabs-gcp-00-73b233a8c272"
LOCATION="US"
CORRIDOR="${1:-mission-street}"
DATASET="${2:-a4i_econ_mission}"
SRC="gs://class-demo/a4i-2026/challenge-3-micro-grants/${CORRIDOR}"
TABLES=(businesses employer_blocks supplies draws_footfall_from borrowed_from tract_demographics)

echo "Loading ${CORRIDOR} into ${PROJECT_ID}.${DATASET} (${LOCATION})..."

if ! bq --project_id="${PROJECT_ID}" show --dataset --format=none "${PROJECT_ID}:${DATASET}" >/dev/null 2>&1; then
  bq --project_id="${PROJECT_ID}" --location="${LOCATION}" mk --dataset --label datacloud:antigravity "${PROJECT_ID}:${DATASET}"
fi

for table in "${TABLES[@]}"; do
  echo "  loading ${table}..."
  bq --project_id="${PROJECT_ID}" --location="${LOCATION}" load \
    --source_format=PARQUET \
    --replace \
    --label datacloud:antigravity \
    "${DATASET}.${table}" \
    "${SRC}/${table}/*.parquet" >/dev/null
done

echo "Done loading ${CORRIDOR} into ${PROJECT_ID}.${DATASET}."
