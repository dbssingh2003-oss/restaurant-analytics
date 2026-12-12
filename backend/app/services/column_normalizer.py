
import re

import pandas as pd
from pandas import DataFrame


COLUMN_ALIASES = {
    "orderid": "order_id",
    "orderdate": "order_date",
    "date": "order_date",
    "transactiondate": "order_date",
    "salesdate": "order_date",

    "quantity": "quantity",
    "qty": "quantity",

    "unitprice": "unit_price",
    "price": "unit_price",
    "sellingprice": "unit_price",

    "productname": "product_name",
    "itemname": "product_name",
    "product": "product_name",
    "item": "product_name",

    "category": "category",
    "categoryname": "category",
}


def normalize_column_name(column: str) -> str:

    # Convert column name to lowercase snake_case
    normalized = re.sub(
        r"[^a-z0-9]+",
        "_",
        str(column).strip().lower()
    ).strip("_")

    # Match common aliases
    compact_name = normalized.replace("_", "")

    return COLUMN_ALIASES.get(
        compact_name,
        normalized
    )


def normalize_columns(df: DataFrame) -> DataFrame:

    # Work on a copy to preserve original dataset
    data = df.copy()

    data.columns = [
        normalize_column_name(column)
        for column in data.columns
    ]

    return data
