# -*- coding: utf-8 -*-
"""Unified data loader for catalog, spec registry, orders, rules, and lexicons."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def load_json(filename: str) -> Any:
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(filename: str, payload: Any) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / filename
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


class HuiGouDataBundle:
    """In-memory snapshot of the HuiGou benchmark data."""

    def __init__(self) -> None:
        self.catalog: List[Dict[str, Any]] = load_json("catalog_60skus.json")
        self.spec_registry: Dict[str, Any] = load_json("spec_registry.json")
        self.orders: List[Dict[str, Any]] = load_json("orders.json")
        self.platform_rules: List[Dict[str, Any]] = load_json("platform_rules.json")
        self.lexicon: Dict[str, Any] = load_json("swahili_lexicon.json")

        self.sku_map: Dict[str, Dict[str, Any]] = {s["sku_id"]: s for s in self.catalog}
        self.order_map: Dict[str, Dict[str, Any]] = {o["order_id"]: o for o in self.orders}
        self.rule_map: Dict[str, Dict[str, Any]] = {r["rule_id"]: r for r in self.platform_rules}
        self.subcat_map: Dict[str, Dict[str, Any]] = self.spec_registry["subcategories"]

    def brand_set(self) -> List[str]:
        return sorted({s["brand"] for s in self.catalog})

    def skus_by_brand(self, brand: str) -> List[Dict[str, Any]]:
        target = brand.strip().lower()
        return [s for s in self.catalog if s["brand"].lower() == target]

    def skus_by_subcat(self, subcat: str) -> List[Dict[str, Any]]:
        return [s for s in self.catalog if s["subcategory"] == subcat]
