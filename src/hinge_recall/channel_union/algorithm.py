from .contracts import ChannelUnion
from fractions import Fraction


def calculate(request: ChannelUnion) -> dict:
    maker_hits = request.maker_hits
    mount_hits = request.mount_hits
    merged = {}
    for channel, candidates in [
        ("maker", maker_hits),
        ("mount", [row["sku"] for row in mount_hits]),
    ]:
        for rank, sku in enumerate(candidates, 1):
            merged.setdefault(sku, {})[channel] = rank

    def score(ranks):
        return sum((Fraction(1, 10 + rank) for rank in ranks.values()), Fraction())

    ordered = sorted(merged, key=lambda sku: (-score(merged[sku]), sku))
    return {
        "hinge_union": [
            {
                "sku": sku,
                "channels": sorted(merged[sku]),
                "rrf": float(score(merged[sku])),
            }
            for sku in ordered
        ]
    }


def make_channel_union_receipt(request: ChannelUnion, output: dict) -> dict:
    if not (
        len(output["hinge_union"])
        == len(set(request.maker_hits) | {x["sku"] for x in request.mount_hits})
    ):
        raise ValueError("channel_union 结果无法与业务输入对账")
    return {
        "dual": sum(len(x["channels"]) == 2 for x in output["hinge_union"]),
        "manufacturer_only_parts": [
            r["sku"] for r in output["hinge_union"] if r["channels"] == ["maker"]
        ],
        "mounting_only_parts": [
            r["sku"] for r in output["hinge_union"] if r["channels"] == ["mount"]
        ],
        "channel_agreement": [
            r["sku"] for r in output["hinge_union"] if len(r["channels"]) == 2
        ],
        "first_pass_fusion_sku": next((r["sku"] for r in output["hinge_union"]), None),
        "maker_entries": len(request.maker_hits),
        "geometry_entries": len(request.mount_hits),
    }
