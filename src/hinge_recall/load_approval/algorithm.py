from .contracts import LoadApproval


def calculate(request: LoadApproval) -> dict:
    hinge_union = request.hinge_union
    hinges = request.hinges
    door_kg = request.door_kg
    pitch = request.pitch
    tolerance = request.tolerance
    inventory = {x["sku"]: x for x in hinges}
    approved, blocked = [], []
    for candidate in hinge_union:
        sku = candidate["sku"]
        stock = inventory.get(sku)
        if not stock or stock["stock"] <= 0:
            reason = "out-of-stock"
        elif abs(stock["pitch"] - pitch) > tolerance:
            reason = "wrong-mount"
        elif stock["kg"] < door_kg:
            reason = "load-exceeds-rating"
        else:
            approved.append(
                candidate
                | {"available": stock["stock"], "reserve_kg": stock["kg"] - door_kg}
            )
            continue
        blocked.append({"sku": sku, "reason": reason})
    return {"approved_hinges": approved, "blocked_hinges": blocked}


def make_load_approval_receipt(request: LoadApproval, output: dict) -> dict:
    if not (
        len(output["approved_hinges"]) + len(output["blocked_hinges"])
        == len(request.hinge_union)
    ):
        raise ValueError("load_approval 结果无法与业务输入对账")
    return {
        "approvals": len(output["approved_hinges"]),
        "required_load_kg": request.door_kg,
        "under_rated_parts": [
            r["sku"]
            for r in output["blocked_hinges"]
            if r["reason"] == "load-exceeds-rating"
        ],
        "stocked_acceptable_units": sum(
            r["available"] for r in output["approved_hinges"]
        ),
        "empty_bins": [
            r["sku"] for r in output["blocked_hinges"] if r["reason"] == "out-of-stock"
        ],
        "wrong_drilling_pattern": [
            r["sku"] for r in output["blocked_hinges"] if r["reason"] == "wrong-mount"
        ],
        "rated_reserve_by_sku": {
            r["sku"]: r["reserve_kg"] for r in output["approved_hinges"]
        },
    }
