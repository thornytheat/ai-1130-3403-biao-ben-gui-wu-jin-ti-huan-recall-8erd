from .contracts import HingePicklist


def calculate(request: HingePicklist) -> dict:
    approved_hinges = request.approved_hinges
    blocked_hinges = request.blocked_hinges
    limit = request.limit
    ranked = sorted(
        approved_hinges, key=lambda row: (-row["rrf"], -row["reserve_kg"], row["sku"])
    )
    selected = ranked[:limit]
    fallback = "stockroom" if selected else "parts-sourcing"
    reserve = ranked[limit:]
    restoration_order = []
    for position, component in enumerate(selected, 1):
        labels = []
        if "maker" not in component["channels"]:
            labels.append("check-interchangeable-before-issue")
        if component["reserve_kg"] == 0:
            labels.append("rated-at-required-load")
        restoration_order.append(
            {
                "part_number": component["sku"],
                "pick_position": position,
                "shop_checks": labels,
                "available_after_one_pick": component["available"] - 1,
            }
        )
    return {
        "decision": "pick" if selected else "source",
        "reason": "compatible-stock" if selected else "no-safe-stock",
        "handoff": {
            "desk": fallback,
            "pick": selected,
            "reserve": [x["sku"] for x in reserve],
            "rejected": blocked_hinges,
            "release_checks": restoration_order,
        },
    }


def make_hinge_picklist_receipt(request: HingePicklist, output: dict) -> dict:
    if not (
        len(output["handoff"]["pick"]) <= request.limit
        and (output["decision"] == "pick") == bool(output["handoff"]["pick"])
    ):
        raise ValueError("hinge_picklist 结果无法与业务输入对账")
    return {
        "picked": len(output["handoff"]["pick"]),
        "pick_capacity": request.limit,
        "alternate_fitting_skus": output["handoff"]["reserve"],
        "original_brand_picks": [
            r["sku"] for r in output["handoff"]["pick"] if "maker" in r["channels"]
        ],
        "interchangeable_only_picks": [
            r["sku"] for r in output["handoff"]["pick"] if r["channels"] == ["mount"]
        ],
        "purchasing_handoff": output["decision"] == "source",
        "selected_bin_stock": sum(r["available"] for r in output["handoff"]["pick"]),
    }
