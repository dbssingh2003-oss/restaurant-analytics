
import numpy as np
import pandas as pd

from app.schemas.business_recommendations import (
    BusinessRecommendation,
    BusinessRecommendationsResponse,
)
from app.services.column_normalizer import normalize_columns


REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "quantity",
    "unit_price",
]


def _clean_names(series: pd.Series) -> pd.Series:
    """Clean product and category names."""

    return (
        series.fillna("")
        .astype(str)
        .str.strip()
    )


def _build_recommendation(
    title: str,
    category: str,
    priority: str,
    description: str,
    supporting_metric: str,
    suggested_action: str,
) -> BusinessRecommendation:

    return BusinessRecommendation(
        title=title,
        category=category,
        priority=priority,
        description=description,
        supporting_metric=supporting_metric,
        suggested_action=suggested_action,
    )


def calculate_business_recommendations(
    df: pd.DataFrame,
    dataset_id: str,
    filename: str,
) -> BusinessRecommendationsResponse:
    """Generate data-driven recommendations from restaurant sales."""

    if df.empty:
        raise ValueError("The dataset contains no rows.")

    data = normalize_columns(df)

    if data.columns.duplicated().any():
        raise ValueError(
            "The dataset contains duplicate columns after normalization."
        )

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing_columns)
        )

    data = data.copy()

    data["quantity"] = pd.to_numeric(
        data["quantity"],
        errors="coerce",
    )

    data["unit_price"] = pd.to_numeric(
        data["unit_price"],
        errors="coerce",
    )

    valid_rows = (
        data["quantity"].notna()
        & data["unit_price"].notna()
        & np.isfinite(data["quantity"])
        & np.isfinite(data["unit_price"])
        & (data["quantity"] > 0)
        & (data["unit_price"] >= 0)
        & data["order_id"].notna()
    )

    data = data.loc[valid_rows].copy()

    if data.empty:
        raise ValueError(
            "The dataset contains no valid sales records."
        )

    data["revenue"] = (
        data["quantity"] * data["unit_price"]
    )

    total_revenue = float(data["revenue"].sum())

    total_orders = int(data["order_id"].nunique())

    average_order_value = (
        total_revenue / total_orders
        if total_orders > 0
        else 0.0
    )

    total_quantity = float(data["quantity"].sum())

    recommendations = []
    insights_summary = []
    limitations = []

    insights_summary.append(
        f"Total recorded revenue: {total_revenue:.2f}."
    )

    insights_summary.append(
        f"Total unique orders: {total_orders}."
    )

    insights_summary.append(
        f"Average order value: {average_order_value:.2f}."
    )

    insights_summary.append(
        f"Total quantity sold: {total_quantity:.2f}."
    )

    # --------------------------------------------------
    # PRODUCT PERFORMANCE
    # --------------------------------------------------

    if "product_name" in data.columns:

        data["product_name"] = _clean_names(
            data["product_name"]
        )

        product_data = data[
            data["product_name"] != ""
        ]

        if not product_data.empty:

            product_summary = (
                product_data.groupby(
                    "product_name",
                    as_index=False,
                )
                .agg(
                    revenue=("revenue", "sum"),
                    quantity_sold=("quantity", "sum"),
                )
                .sort_values(
                    "revenue",
                    ascending=False,
                )
            )

            top_product = product_summary.iloc[0]

            recommendations.append(
                _build_recommendation(
                    title="Your highest-revenue product",
                    category="product_performance",
                    priority="medium",
                    description=(
                        f"{top_product['product_name']} generated "
                        f"the highest recorded product revenue."
                    ),
                    supporting_metric=(
                        f"Revenue: {top_product['revenue']:.2f}; "
                        f"Quantity sold: "
                        f"{top_product['quantity_sold']:.2f}"
                    ),
                    suggested_action=(
                        "Monitor its availability and continue "
                        "tracking its sales performance."
                    ),
                )
            )

            if len(product_summary) >= 2:

                median_revenue = float(
                    product_summary["revenue"].median()
                )

                low_product = (
                    product_summary
                    .sort_values("revenue")
                    .iloc[0]
                )

                if float(low_product["revenue"]) < median_revenue:

                    recommendations.append(
                        _build_recommendation(
                            title="Review lower-revenue products",
                            category="product_performance",
                            priority="low",
                            description=(
                                f"{low_product['product_name']} "
                                "generated less revenue than the "
                                "median product in this dataset."
                            ),
                            supporting_metric=(
                                f"Product revenue: "
                                f"{low_product['revenue']:.2f}; "
                                f"Median product revenue: "
                                f"{median_revenue:.2f}"
                            ),
                            suggested_action=(
                                "Review its menu placement, pricing, "
                                "customer feedback, and sales trend "
                                "before deciding on changes."
                            ),
                        )
                    )

        else:
            limitations.append(
                "Product names are missing or blank. "
                "Product-level recommendations cannot be generated."
            )

    else:
        limitations.append(
            "No product_name column was found. "
            "Product-level recommendations are unavailable."
        )

    # --------------------------------------------------
    # CATEGORY PERFORMANCE
    # --------------------------------------------------

    if "category" in data.columns:

        data["category"] = _clean_names(
            data["category"]
        )

        category_data = data[
            data["category"] != ""
        ]

        if not category_data.empty:

            category_summary = (
                category_data.groupby(
                    "category",
                    as_index=False,
                )
                .agg(
                    revenue=("revenue", "sum"),
                    quantity_sold=("quantity", "sum"),
                )
                .sort_values(
                    "revenue",
                    ascending=False,
                )
            )

            top_category = category_summary.iloc[0]

            recommendations.append(
                _build_recommendation(
                    title="Your leading revenue category",
                    category="category_performance",
                    priority="medium",
                    description=(
                        f"{top_category['category']} "
                        "generated the highest recorded category revenue."
                    ),
                    supporting_metric=(
                        f"Revenue: {top_category['revenue']:.2f}; "
                        f"Quantity sold: "
                        f"{top_category['quantity_sold']:.2f}"
                    ),
                    suggested_action=(
                        "Monitor this category's contribution "
                        "to overall restaurant revenue."
                    ),
                )
            )

            if len(category_summary) >= 2:

                median_category_revenue = float(
                    category_summary["revenue"].median()
                )

                low_category = (
                    category_summary
                    .sort_values("revenue")
                    .iloc[0]
                )

                if (
                    float(low_category["revenue"])
                    < median_category_revenue
                ):

                    recommendations.append(
                        _build_recommendation(
                            title="Review lower-revenue categories",
                            category="category_performance",
                            priority="low",
                            description=(
                                f"{low_category['category']} "
                                "generated less revenue than the "
                                "median category in this dataset."
                            ),
                            supporting_metric=(
                                f"Category revenue: "
                                f"{low_category['revenue']:.2f}; "
                                f"Median category revenue: "
                                f"{median_category_revenue:.2f}"
                            ),
                            suggested_action=(
                                "Review the products and sales "
                                "contribution within this category."
                            ),
                        )
                    )

        else:
            limitations.append(
                "Category values are missing or blank. "
                "Category-level recommendations cannot be generated."
            )

    else:
        limitations.append(
            "No category column was found. "
            "Category-level recommendations are unavailable."
        )

    limitations.append(
        "Recommendations are based on recorded sales revenue "
        "and quantity, not profit margins, inventory, customer "
        "preferences, or operating costs."
    )

    limitations.append(
        "Lower revenue does not necessarily mean a product "
        "or category is unprofitable or should be removed."
    )

    return BusinessRecommendationsResponse(
        dataset_id=dataset_id,
        filename=filename,
        total_recommendations=len(recommendations),
        recommendations=recommendations,
        insights_summary=insights_summary,
        limitations=limitations,
    )
