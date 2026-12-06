# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION.
# SPDX-License-Identifier: Apache-2.0

# Fact tables lead with their date key so that each file and row group covers a narrow date range, and
# date predicates (and dynamic filters built from date_dim) can skip row groups. The item key comes
# second because item is the most commonly joined and filtered dimension after date. Dimension tables
# are sorted by their surrogate key. NULL keys sort last.
TPCDS_SORT_KEYS = {
    "store_sales": ("ss_sold_date_sk", "ss_item_sk"),
    "store_returns": ("sr_returned_date_sk", "sr_item_sk"),
    "catalog_sales": ("cs_sold_date_sk", "cs_item_sk"),
    "catalog_returns": ("cr_returned_date_sk", "cr_item_sk"),
    "web_sales": ("ws_sold_date_sk", "ws_item_sk"),
    "web_returns": ("wr_returned_date_sk", "wr_item_sk"),
    "inventory": ("inv_date_sk", "inv_item_sk", "inv_warehouse_sk"),
    "call_center": ("cc_call_center_sk",),
    "catalog_page": ("cp_catalog_page_sk",),
    "customer": ("c_customer_sk",),
    "customer_address": ("ca_address_sk",),
    "customer_demographics": ("cd_demo_sk",),
    "date_dim": ("d_date_sk",),
    "household_demographics": ("hd_demo_sk",),
    "income_band": ("ib_income_band_sk",),
    "item": ("i_item_sk",),
    "promotion": ("p_promo_sk",),
    "reason": ("r_reason_sk",),
    "ship_mode": ("sm_ship_mode_sk",),
    "store": ("s_store_sk",),
    "time_dim": ("t_time_sk",),
    "warehouse": ("w_warehouse_sk",),
    "web_page": ("wp_web_page_sk",),
    "web_site": ("web_site_sk",),
}

# lineitem and orders lead with the dates that most queries filter on, then the order key so that
# the lineitem rows of one order stay together.
TPCH_SORT_KEYS = {
    "lineitem": ("l_shipdate", "l_orderkey"),
    "orders": ("o_orderdate", "o_orderkey"),
    "customer": ("c_custkey",),
    "part": ("p_partkey",),
    "partsupp": ("ps_partkey", "ps_suppkey"),
    "supplier": ("s_suppkey",),
    "nation": ("n_nationkey",),
    "region": ("r_regionkey",),
}

SORT_KEYS = {"tpch": TPCH_SORT_KEYS, "tpcds": TPCDS_SORT_KEYS}
