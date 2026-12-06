# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION.
# SPDX-License-Identifier: Apache-2.0

import os
import re
import statistics

import pyarrow.parquet as pq
import pytest
from generate_data_files import generate_data_files
from table_sort_keys import SORT_KEYS

_TARGET_FILE_BYTES = 4 * 1024 * 1024
_RELATIVE_TOLERANCE = 0.20


@pytest.mark.parametrize("parquet_writer", ["duckdb", "arrow"])
def test_sorted_tables_with_target_file_bytes(setup_and_teardown, parquet_writer):
    """Validate that --sort-tables and --target-file-bytes produce ordered, evenly sized files.

    Verifies that:
    - Reading each table's files in part order yields rows in sort-key order, with NULL keys last
    - The median size of non-final files is within 20% of the target
    - The arrow writer delta-encodes every integer, date, and decimal column
    """
    data_dir_path, args = setup_and_teardown
    args.convert_decimals_to_floats = False
    args.sort_tables = True
    args.target_file_bytes = _TARGET_FILE_BYTES
    args.approx_row_group_bytes = _TARGET_FILE_BYTES
    args.parquet_writer = parquet_writer
    generate_data_files(args)

    for table, keys in SORT_KEYS[args.benchmark_type].items():
        file_paths = get_part_file_paths(f"{data_dir_path}/{table}")
        assert_sorted(file_paths, keys)
        sizes = [os.path.getsize(path) for path in file_paths[:-1]]
        if sizes:
            assert statistics.median(sizes) == pytest.approx(_TARGET_FILE_BYTES, rel=_RELATIVE_TOLERANCE), table
        if parquet_writer == "arrow":
            assert_integer_columns_delta_encoded(file_paths[0])


def assert_integer_columns_delta_encoded(path):
    metadata = pq.ParquetFile(path).metadata
    row_group = metadata.row_group(0)
    for index in range(row_group.num_columns):
        column = row_group.column(index)
        if column.physical_type in ("INT32", "INT64"):
            assert "DELTA_BINARY_PACKED" in column.encodings, f"{path} {column.path_in_schema} {column.encodings}"
            assert not column.has_dictionary_page, f"{path} {column.path_in_schema} has a dictionary"


def get_part_file_paths(table_dir):
    names = [name for name in os.listdir(table_dir) if name.endswith(".parquet")]
    names.sort(key=lambda name: int(re.search(r"-(\d+)\.parquet$", name).group(1)))
    return [f"{table_dir}/{name}" for name in names]


def assert_sorted(file_paths, keys):
    previous = None
    for path in file_paths:
        table = pq.read_table(path, columns=list(keys))
        columns = [table.column(key).to_pylist() for key in keys]
        for row in zip(*columns):
            current = tuple((value is None, value) if value is not None else (True, 0) for value in row)
            assert previous is None or previous <= current, f"{path} is out of order at {row}"
            previous = current
