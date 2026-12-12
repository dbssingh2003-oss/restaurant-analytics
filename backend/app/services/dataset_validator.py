
from pandas import (
    DataFrame,
    Timestamp,
    to_datetime,
    to_numeric,
)

from app.schemas.dataset import DatasetValidationResponse
from app.services.column_normalizer import normalize_columns


REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "quantity",
    "unit_price",
]


def validate_dataset(
    df: DataFrame,
    filename: str
) -> DatasetValidationResponse:

    # Normalize column names using common aliases
    normalized_df = normalize_columns(df)

    # Detect duplicate columns after normalization
    duplicate_columns = (
        normalized_df.columns[
            normalized_df.columns.duplicated()
        ].unique().tolist()
    )

    # Find missing required columns
    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in normalized_df.columns
    ]

    errors = []
    warnings = []

    # Check required columns
    if missing_columns:
        errors.append(
            "Missing required columns: "
            + ", ".join(missing_columns)
        )

    # Check duplicate columns
    if duplicate_columns:
        errors.append(
            "Duplicate column names after normalization: "
            + ", ".join(duplicate_columns)
        )

    # Check empty dataset
    if df.empty:
        errors.append(
            "The uploaded dataset contains no data rows."
        )

    # Check missing or blank order IDs
    if (
        "order_id" in normalized_df.columns
        and "order_id" not in duplicate_columns
        and not df.empty
    ):

        order_ids = normalized_df["order_id"]

        missing_or_blank_ids = (
            order_ids.isna()
            | order_ids.astype(str).str.strip().eq("")
        )

        if missing_or_blank_ids.any():
            errors.append(
                "Column 'order_id' contains missing or blank values."
            )

    # Validate dates and numeric values
    if (
        not missing_columns
        and not duplicate_columns
        and not df.empty
    ):

        # Convert order dates
        parsed_dates = to_datetime(
            normalized_df["order_date"],
            errors="coerce"
        )

        # Check invalid or missing dates
        invalid_dates = parsed_dates.isna()

        if invalid_dates.any():
            errors.append(
                "Column 'order_date' contains invalid dates."
            )

        # Check future dates
        today = Timestamp.now().normalize()

        future_dates = (
            parsed_dates.dt.normalize() > today
        )

        if future_dates.any():
            errors.append(
                "Column 'order_date' contains future dates."
            )

        # Validate quantity and unit price
        for column in ["quantity", "unit_price"]:

            values = to_numeric(
                normalized_df[column],
                errors="coerce"
            )

            # Check missing or non-numeric values
            if values.isna().any():
                errors.append(
                    f"Column '{column}' contains "
                    "non-numeric or missing values."
                )

            # Detect positive and negative infinity
            infinite_values = values.isin([
                float("inf"),
                float("-inf")
            ])

            if infinite_values.any():
                errors.append(
                    f"Column '{column}' contains infinite values."
                )

            # Exclude infinite and missing values
            valid_values = values[
                ~infinite_values
            ].dropna()

            # Quantity must be greater than zero
            if column == "quantity" and (
                valid_values <= 0
            ).any():
                errors.append(
                    "Quantity must be greater than zero."
                )

            # Unit price cannot be negative
            if column == "unit_price" and (
                valid_values < 0
            ).any():
                errors.append(
                    "Unit price cannot be negative."
                )

    # Return validation response
    return DatasetValidationResponse(
        filename=filename,
        is_valid=len(errors) == 0,
        row_count=len(df),
        column_count=len(df.columns),
        missing_columns=missing_columns,
        errors=errors,
        warnings=warnings,
    )
