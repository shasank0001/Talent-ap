"""Shared synthetic catalogue fixtures."""

import json
from dataclasses import replace

import pytest

from shopping.config import Settings


@pytest.fixture
def settings(tmp_path):
    rows = [
        {
            "product_id": "A",
            "title": "Acme CloudGo Running Shoes - Blue",
            "brand": "Acme",
            "category": "Footwear",
            "sub_category": "Running Shoes",
            "attributes": {"colour": "blue", "material": "cotton", "water_resistant": False},
            "price_inr": 500,
            "mrp_inr": 700,
            "stock_status": "out_of_stock",
            "rating": None,
            "review_count": 0,
        },
        {
            "product_id": "B",
            "title": "Acme CloudGo Running Shoes - Green",
            "brand": "Acme",
            "category": "Footwear",
            "sub_category": "Running Shoes",
            "attributes": {"colour": "green", "material": "cotton blend", "water_resistant": True},
            "price_inr": 800,
            "mrp_inr": 900,
            "stock_status": "low_stock",
            "rating": 4.0,
            "review_count": 10,
        },
        {
            "product_id": "C",
            "title": "Acme GlideFit Running Shoes - Navy",
            "brand": "Acme",
            "category": "Footwear",
            "sub_category": "Running Shoes",
            "attributes": {"colour": "navy", "material": "cotton"},
            "price_inr": 600,
            "mrp_inr": 700,
            "stock_status": "in_stock",
            "rating": 4.5,
            "review_count": 10,
        },
        {
            "product_id": "D",
            "title": "Acme PearlGo Lip Balm",
            "brand": "Acme",
            "category": "Beauty",
            "sub_category": "Lip Balm",
            "attributes": {"pack_of": 1},
            "price_inr": 100,
            "mrp_inr": 120,
            "stock_status": "in_stock",
            "rating": None,
            "review_count": 0,
        },
        {
            "product_id": "E",
            "title": "Acme PearlGo Lip Balm",
            "brand": "Acme",
            "category": "Beauty",
            "sub_category": "Lip Balm",
            "attributes": {"pack_of": 2},
            "price_inr": 180,
            "mrp_inr": 200,
            "stock_status": "in_stock",
            "rating": None,
            "review_count": 0,
        },
    ]
    (tmp_path / "catalogue.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (tmp_path / "policy.md").write_text(
        "## 2. Shipping\n### 2.1 Charges\nFree on orders of ₹499 or more.\n"
        "## 3. Warranty\n### 3.1 Brand warranty\n"
        "If warranty_months is absent there is no brand warranty.\n"
    )
    return replace(Settings(), data_dir=tmp_path)
