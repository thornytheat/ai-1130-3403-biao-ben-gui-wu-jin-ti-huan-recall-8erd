from .contracts import ManufacturerCodes
import re


def calculate(request: ManufacturerCodes) -> dict:
    model = request.model
    hinges = request.hinges
    key = re.sub(r"[^A-Z0-9]", "", model.upper())
    by_code = {}
    for stock in hinges:
        canonical = re.sub(r"[^A-Z0-9]", "", stock["code"].upper())
        if not canonical:
            continue
        by_code.setdefault(canonical, []).append(stock["sku"])
    return {
        "maker_hits": sorted(by_code.get(key, [])),
        "canonical_code": key,
        "catalog_codes": len(by_code),
    }


def make_manufacturer_codes_receipt(request: ManufacturerCodes, output: dict) -> dict:
    if not (set(output["maker_hits"]) <= {x["sku"] for x in request.hinges}):
        raise ValueError("manufacturer_codes 结果无法与业务输入对账")
    return {
        "exact_candidates": len(output["maker_hits"]),
        "requested_manufacturer_code": output["canonical_code"],
        "manufacturer_match_total": len(output["maker_hits"]),
        "matched_skus_at_zero_stock": [
            r["sku"]
            for r in request.hinges
            if r["sku"] in output["maker_hits"] and r["stock"] == 0
        ],
        "original_inventory_for_code": sum(
            r["stock"] for r in request.hinges if r["sku"] in output["maker_hits"]
        ),
        "highest_manufacturer_rating": max(
            (r["kg"] for r in request.hinges if r["sku"] in output["maker_hits"]),
            default=None,
        ),
        "unresolved_catalog_codes": sum(not r["code"].strip() for r in request.hinges),
    }
