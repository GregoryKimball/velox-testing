# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION.
# SPDX-License-Identifier: Apache-2.0

from typing import NamedTuple

import pyarrow as pa
import pyarrow.parquet as pq

# pyarrow switches a column chunk from dictionary to PLAIN pages once its dictionary page passes this
# limit, so only columns whose sampled dictionary is a small fraction of it keep a dictionary.
_DICTIONARY_PAGE_BYTES = 1024 * 1024
_MAX_DICTIONARY_FRACTION = 0.25
_BATCH_ROWS = 122_880
# GPU readers decode DELTA_BINARY_PACKED one page at a time, so a byte-only page limit leaves narrow delta
# columns with a few multi-million-value pages that decode far slower than many small ones.
_MAX_ROWS_PER_PAGE = 20_000


class ArrowParquetOptions(NamedTuple):
    dictionary_columns: tuple
    column_encodings: dict
    sorting_columns: tuple
    data_page_bytes: int


def choose_arrow_parquet_options(conn, sample_query, sort_keys, data_page_bytes):
    """Pick one encoding per column that holds for the whole column chunk.

    Integer, date, and decimal columns use DELTA_BINARY_PACKED. Other columns keep a dictionary only when
    the sampled dictionary cannot approach the size at which pyarrow falls back to PLAIN; otherwise strings
    use DELTA_LENGTH_BYTE_ARRAY and floats use BYTE_STREAM_SPLIT.
    """
    schema = conn.execute(f"SELECT * FROM ({sample_query}) LIMIT 0").to_arrow_table().schema
    dictionary_bytes = ", ".join(
        f'approx_count_distinct("{field.name}") * (avg(strlen("{field.name}"::VARCHAR)) + 4)'
        for field in schema
    )
    sampled_dictionary_bytes = conn.execute(f"SELECT {dictionary_bytes} FROM ({sample_query})").fetchone()

    dictionary_columns = []
    column_encodings = {}
    for field, sampled_bytes in zip(schema, sampled_dictionary_bytes):
        if is_integer_backed(field.type):
            column_encodings[field.name] = "DELTA_BINARY_PACKED"
        elif (sampled_bytes or 0) <= _MAX_DICTIONARY_FRACTION * _DICTIONARY_PAGE_BYTES:
            dictionary_columns.append(field.name)
        elif pa.types.is_floating(field.type):
            column_encodings[field.name] = "BYTE_STREAM_SPLIT"
        elif pa.types.is_string(field.type) or pa.types.is_large_string(field.type):
            column_encodings[field.name] = "DELTA_LENGTH_BYTE_ARRAY"
        else:
            column_encodings[field.name] = "PLAIN"
    return ArrowParquetOptions(tuple(dictionary_columns), column_encodings, tuple(sort_keys), data_page_bytes)


def is_integer_backed(arrow_type):
    # Decimals are written as INT32/INT64 (store_decimal_as_integer), so they delta-encode like integers.
    if pa.types.is_decimal(arrow_type):
        return arrow_type.precision <= 18
    return pa.types.is_integer(arrow_type) or pa.types.is_date(arrow_type)


def write_parquet_with_arrow(select_query, file_path, rows_per_row_group, conn, options):
    """Stream a DuckDB query into a Snappy Parquet file with row groups of exactly rows_per_row_group rows."""
    reader = conn.execute(select_query).to_arrow_reader(_BATCH_ROWS)
    schema = reader.schema
    sorting_columns = [pq.SortingColumn(schema.get_field_index(name)) for name in options.sorting_columns] or None
    with pq.ParquetWriter(
        file_path,
        schema,
        version="2.6",
        compression="snappy",
        use_dictionary=list(options.dictionary_columns),
        dictionary_pagesize_limit=_DICTIONARY_PAGE_BYTES,
        column_encoding=options.column_encodings or None,
        store_decimal_as_integer=True,
        data_page_size=options.data_page_bytes,
        max_rows_per_page=_MAX_ROWS_PER_PAGE,
        write_page_index=True,
        sorting_columns=sorting_columns,
    ) as writer:
        pending = []
        pending_rows = 0
        for batch in reader:
            pending.append(batch)
            pending_rows += batch.num_rows
            while pending_rows >= rows_per_row_group:
                table = pa.Table.from_batches(pending, schema)
                writer.write_table(table.slice(0, rows_per_row_group), row_group_size=rows_per_row_group)
                rest = table.slice(rows_per_row_group)
                pending, pending_rows = rest.to_batches(), rest.num_rows
        if pending_rows:
            writer.write_table(pa.Table.from_batches(pending, schema), row_group_size=rows_per_row_group)
