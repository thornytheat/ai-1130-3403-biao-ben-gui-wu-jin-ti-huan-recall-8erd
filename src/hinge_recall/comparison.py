from .workflow import run

LOAD_VOID = "load-exceeds-rating"
CAPACITY_TRIM = "capacity-trim"
NO_LONGER_APPROVED = "no-longer-approved"


def compare(original: dict, amendment: dict) -> dict:
    """重放原更换单与更正单据，只交出一张发布差异单。"""
    baseline, revised = run(original), run(amendment)
    entries = []
    for prior, update in zip(baseline["stages"], revised["stages"], strict=True):
        if prior["output_sha256"] != update["output_sha256"]:
            entries.append(
                {
                    "stage": prior["stage"],
                    "before": prior["data"],
                    "after": update["data"],
                }
            )
    before, after = baseline["result"], revised["result"]
    return dict(
        before=before,
        after=after,
        changes=entries,
        first_changed_stage=entries[0]["stage"] if entries else None,
        decisions_differ=before["decision"] != after["decision"],
        action=release_difference(baseline, revised),
    )


def _stage_data(receipt):
    return {entry["stage"]: entry["data"] for entry in receipt["stages"]}


def release_difference(baseline: dict, revised: dict) -> dict:
    """把两次独立重放折叠成一张发布差异单。

    差异单按发布动作分三份名单:

    * ``withdraw`` —— 原单已备料、更正后不再领用，须撤回库房；
    * ``keep`` —— 两单都在拣货位，仍可领用；
    * ``substitutes`` —— 更正后替补进入拣货的货号。

    编码更正后只剩尺寸近似货号时，相关货号列入 ``compatible_only``，
    只能按兼容件签发；失去原厂渠道的货号同时列入 ``brand_voided``，
    原厂身份随之失效。承重规则更新后，原先放行而现在额定不足的货号
    列入 ``voided``，未获替补的缺口移交采购（``purchase_handoff``），
    额定不足的件绝不进入 ``keep`` 或 ``substitutes``。

    ``outcome`` 结合替补是否齐全与已备料状态裁决。未备料时整单换发
    不会压住别处已备料的门；一旦已备料，就只替换坏件、保留可用件，
    并用显式撤回名单注销旧领用依据，避免旧单出现两套领用依据。替补
    不齐时只补能补的，余量转采购；无一可发时整单撤回并转采购。
    """
    before, after = baseline["result"], revised["result"]
    prior, update = _stage_data(baseline), _stage_data(revised)
    channels_before = {
        row["sku"]: set(row["channels"])
        for row in prior["channel_union"]["hinge_union"]
    }
    channels_after = {
        row["sku"]: set(row["channels"])
        for row in update["channel_union"]["hinge_union"]
    }
    blocked_after = {
        row["sku"]: row["reason"] for row in update["load_approval"]["blocked_hinges"]
    }

    committed = [item["sku"] for item in before["handoff"]["pick"]]
    planned = [item["sku"] for item in after["handoff"]["pick"]]
    reserved = list(after["handoff"]["reserve"])
    committed_set, planned_set, reserved_set = set(committed), set(planned), set(reserved)

    def lost_brand(sku: str) -> bool:
        return (
            "maker" in channels_before.get(sku, set())
            and "maker" not in channels_after.get(sku, set())
        )

    def compatible_only(sku: str) -> bool:
        """拣货位上的货号是否只能按兼容件列明。"""
        return sku in planned_set and "maker" not in channels_after.get(sku, set())

    withdraw = []
    for sku in committed:
        if sku in planned_set:
            continue
        if sku in reserved_set:
            reason = CAPACITY_TRIM
        else:
            reason = blocked_after.get(sku, NO_LONGER_APPROVED)
        withdraw.append(
            {
                "sku": sku,
                "reason": reason,
                "brand_voided": lost_brand(sku),
                "compatible_only": compatible_only(sku),
            }
        )

    keep = [
        {
            "sku": sku,
            "brand_voided": lost_brand(sku),
            "compatible_only": compatible_only(sku),
        }
        for sku in committed
        if sku in planned_set
    ]
    substitutes = [
        {
            "sku": sku,
            "brand_voided": lost_brand(sku),
            "compatible_only": compatible_only(sku),
        }
        for sku in planned
        if sku not in committed_set
    ]

    # 超出清单容量退回库房的件仍有库存可供别处，不算坏件缺口；只有
    # 真正不能发出的货号才需要替补或采购。
    replacements = [row for row in withdraw if row["reason"] != CAPACITY_TRIM]
    substitutes_complete = len(substitutes) >= len(replacements)
    uncovered = replacements[len(substitutes):]
    purchase_handoff = [
        {"sku": row["sku"], "reason": row["reason"]} for row in uncovered
    ]

    approved_before = [row["sku"] for row in prior["load_approval"]["approved_hinges"]]
    voided = [sku for sku in approved_before if blocked_after.get(sku) == LOAD_VOID]

    prepared = bool(committed)
    relabelled = any(row["brand_voided"] for row in keep)
    if not (withdraw or substitutes or voided or relabelled):
        outcome = "no-change"
    elif not prepared:
        outcome = "issue"
    elif not planned:
        outcome = "recall-and-source"
    elif replacements:
        outcome = "swap" if substitutes_complete else "swap-and-source"
    elif withdraw:
        outcome = "trim"
    elif relabelled:
        outcome = "relabel"
    else:
        outcome = "augment"

    compatible = [
        row["sku"] for row in keep + substitutes if row["compatible_only"]
    ]
    brand_voided = [row["sku"] for row in keep + substitutes if row["brand_voided"]]
    brand_voided += [row["sku"] for row in withdraw if row["brand_voided"]]

    return {
        "task": "reconcile-pick-ticket" if planned else "open-external-purchase",
        "outcome": outcome,
        "prepared": prepared,
        "substitutes_complete": substitutes_complete,
        "withdraw": [row["sku"] for row in withdraw],
        "keep": [row["sku"] for row in keep],
        "substitutes": [row["sku"] for row in substitutes],
        "withdraw_reasons": {row["sku"]: row["reason"] for row in withdraw},
        "compatible_only": compatible,
        "brand_voided": brand_voided,
        "voided": voided,
        "purchase_handoff": purchase_handoff,
        "next_desk": after["handoff"]["desk"],
        "alternates": reserved,
        "return_to_bin": [row["sku"] for row in withdraw],
        "reserve_from_bin": [row["sku"] for row in substitutes],
        "leave_reserved": [row["sku"] for row in keep],
    }
