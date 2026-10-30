import json

import pytest

from shopagent.catalogue import Catalogue
from shopagent.schema import Understanding
from shopagent.tools import Session, Tools


@pytest.fixture
def tools(tmp_path):
    rows = []
    for pid, line, capacity, price, water in [
        ("A", "CloudGo", 1, 400, False),
        ("B", "CloudGo", 1.5, 600, True),
        ("C", "CloudGo", 2, 700, None),
        ("D", "OtherGo", 1.5, 800, True),
    ]:
        rows.append(
            {
                "product_id": pid,
                "title": f"Acme {line} Glass Kettle {capacity} L",
                "brand": "Acme",
                "sub_category": "Electric Kettles",
                "category": "Appliances",
                "price_inr": price,
                "mrp_inr": price + 200,
                "stock_status": "in_stock",
                "rating": 4.5,
                "review_count": 20,
                "attributes": {
                    "capacity_l": capacity,
                    "material": "glass",
                    **({"water_resistant": water} if water is not None else {}),
                },
            }
        )
    (tmp_path / "catalogue.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    (tmp_path / "policy.md").write_text(
        "## 1. Delivery\n### 1.1 Charges\nDelivery is free over ₹499.\n"
    )
    u = Understanding(
        english_request="Show CloudGo kettles at least 1.5 L and tell price and country of origin",
        operation="new",
        goals=["find kettle"],
    )
    return Tools(Catalogue(tmp_path), Session(), u, u.english_request)
