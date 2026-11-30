from .workflow import run


def compare(original: dict, amendment: dict) -> dict:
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
        action=business_action(before, after),
    )


def business_action(before, after):
    committed = {item["sku"] for item in before["handoff"]["pick"]}
    requested = {item["sku"] for item in after["handoff"]["pick"]}
    return {
        "task": "reconcile-pick-ticket" if requested else "open-external-purchase",
        "return_to_bin": sorted(committed - requested),
        "reserve_from_bin": sorted(requested - committed),
        "leave_reserved": sorted(requested & committed),
        "next_desk": after["handoff"]["desk"],
        "alternates": after["handoff"]["reserve"],
    }
