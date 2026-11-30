from .contracts import MountNeighbors
from bisect import bisect_left, bisect_right


def calculate(request: MountNeighbors) -> dict:
    hinges = request.hinges
    pitch = request.pitch
    tolerance = request.tolerance
    entries = sorted((x["pitch"], x["sku"]) for x in hinges if x["pitch"] > 0)
    distances = [item[0] for item in entries]
    low = bisect_left(distances, pitch - tolerance)
    high = bisect_right(distances, pitch + tolerance)
    rows = [{"sku": sku, "distance": abs(mm - pitch)} for mm, sku in entries[low:high]]
    rows.sort(key=lambda row: (row["distance"], row["sku"]))
    return {"mount_hits": rows, "range_mm": [pitch - tolerance, pitch + tolerance]}


def make_mount_neighbors_receipt(request: MountNeighbors, output: dict) -> dict:
    if not (all(x["distance"] <= request.tolerance for x in output["mount_hits"])):
        raise ValueError("mount_neighbors 结果无法与业务输入对账")
    return {
        "candidates": len(output["mount_hits"]),
        "requested_pitch_mm": request.pitch,
        "closest_candidate_mm": min(
            (r["distance"] for r in output["mount_hits"]), default=None
        ),
        "exact_mount_skus": [
            r["sku"] for r in output["mount_hits"] if r["distance"] == 0
        ],
        "width_of_tolerance_band": 2 * request.tolerance,
        "candidate_mounts_in_range": {
            r["sku"]: r["pitch"]
            for r in request.hinges
            if r["sku"] in {h["sku"] for h in output["mount_hits"]}
        },
        "clipped_geometry_count": sum(r["pitch"] <= 0 for r in request.hinges),
    }
