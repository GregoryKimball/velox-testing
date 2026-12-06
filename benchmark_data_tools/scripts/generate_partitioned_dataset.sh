#!/bin/bash

# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION.
# SPDX-License-Identifier: Apache-2.0

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCHMARK_DATA_TOOLS_DIR="$SCRIPT_DIR/.."
REPO_ROOT="$BENCHMARK_DATA_TOOLS_DIR/.."
RUN_PY_SCRIPT="$REPO_ROOT/scripts/run_py_script.sh"
GENERATE_DATA_FILES="$BENCHMARK_DATA_TOOLS_DIR/generate_data_files.py"

TARGET_FILE_BYTES=$((128 * 1024 * 1024))

show_help() {
    cat <<EOF
Usage: $(basename "$0") -b <tpch|tpcds> -s <scale factor> -d <data dir> [options]

Generate a decimal dataset whose tables are sorted by the keys in table_sort_keys.py (date keys first
for fact tables) and split into files of about 128 MiB compressed. Files keep the usual
<data dir>/<table>/<table>-<part>.parquet layout with no partition subdirectories, and each file holds
a contiguous sort-key range. Files are written by pyarrow with Snappy, ~1 MiB pages, and
DELTA_BINARY_PACKED for integer, date, and decimal columns.

Options:
  -b, --benchmark-type      tpch or tpcds.
  -s, --scale-factor        Scale factor, e.g. 1000 or 3000.
  -d, --data-dir-path       Output directory.
  --target-file-bytes       Compressed file size target in bytes (default: $TARGET_FILE_BYTES).

Other options are forwarded to generate_data_files.py, e.g. -j, --memory-limit, -v.
EOF
}

SCRIPT_ARGS=()
while [[ $# -gt 0 ]]; do
    case "$1" in
        -h|--help)
            show_help
            exit 0
            ;;
        --target-file-bytes)
            TARGET_FILE_BYTES="$2"
            shift 2
            ;;
        *)
            SCRIPT_ARGS+=("$1")
            shift
            ;;
    esac
done

cd "$BENCHMARK_DATA_TOOLS_DIR"
"$RUN_PY_SCRIPT" -p "$GENERATE_DATA_FILES" -- \
    --sort-tables --target-file-bytes "$TARGET_FILE_BYTES" --parquet-writer arrow "${SCRIPT_ARGS[@]}"
