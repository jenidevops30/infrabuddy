#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="${ROOT_DIR}/build/lambda"
OUTPUT_ZIP="${ROOT_DIR}/infrabuddy_lambda.zip"

rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

python -m pip install --disable-pip-version-check --no-cache-dir \
  --target "${BUILD_DIR}" "${ROOT_DIR}[chatops]"

(
  cd "${BUILD_DIR}"
  zip -qr "${OUTPUT_ZIP}" .
)

echo "Created ${OUTPUT_ZIP}"
