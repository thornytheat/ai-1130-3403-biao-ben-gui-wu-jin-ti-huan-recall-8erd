from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "排序前硬性验算孔距、柜门载荷和在库数量，记录首个不符项。"
STAGE = "load_approval"


class HingeUnionValueItem(TypedDict):
    channels: list[JsonValue]
    rrf: float
    sku: StrictStr


class HingesValueItem(TypedDict):
    code: StrictStr
    kg: StrictInt
    pitch: StrictInt
    sku: StrictStr
    stock: StrictInt


class LoadApproval(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    hinge_union: list[HingeUnionValueItem]
    hinges: list[HingesValueItem]
    door_kg: StrictInt
    pitch: StrictInt
    tolerance: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.door_kg > 0 and self.tolerance >= 0):
            raise ValueError("载荷应为正且容差非负")
        if not (len({c["sku"] for c in self.hinge_union}) == len(self.hinge_union)):
            raise ValueError("候选进入承重裁决前应已去重")
        if not (
            all(
                set(c["channels"]) <= {"maker", "mount"} and c["channels"]
                for c in self.hinge_union
            )
        ):
            raise ValueError("候选须提供已知召回渠道")
        if not (len({r["sku"] for r in self.hinges}) == len(self.hinges)):
            raise ValueError("负载核验目录中的货号不能覆盖")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> LoadApproval:
    try:
        return LoadApproval.model_validate(values)
    except ValidationError as error:
        issues = [
            dict(
                field=".".join(map(str, item["loc"])) or "business_data",
                kind=item["type"],
            )
            for item in error.errors(
                include_input=False, include_context=False, include_url=False
            )
        ]
        for item, issue in zip(error.errors(include_input=False), issues, strict=True):
            if not item["loc"]:
                issue["detail"] = item["msg"]
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = LoadApproval.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
