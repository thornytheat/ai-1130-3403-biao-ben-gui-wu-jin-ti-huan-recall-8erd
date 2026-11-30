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


POLICY = "签发指定容量的拣货清单；无合格货号则生成备件采购工单。"
STAGE = "hinge_picklist"


class ApprovedHingesValueItem(TypedDict):
    available: StrictInt
    channels: list[JsonValue]
    reserve_kg: StrictInt
    rrf: float
    sku: StrictStr


class BlockedHingesValueItem(TypedDict):
    reason: StrictStr
    sku: StrictStr


class HingePicklist(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    approved_hinges: list[ApprovedHingesValueItem]
    blocked_hinges: list[BlockedHingesValueItem]
    limit: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (1 <= self.limit <= 25):
            raise ValueError("拣货清单容量为一至二十五")
        if not (
            all(
                x["available"] > 0 and x["reserve_kg"] >= 0
                for x in self.approved_hinges
            )
        ):
            raise ValueError("配件库存在库且承重须合格")
        if not (
            not (
                {r["sku"] for r in self.approved_hinges}
                & {r["sku"] for r in self.blocked_hinges}
            )
        ):
            raise ValueError("同一铰链不能同时放行和封存")
        if not (
            len({r["sku"] for r in self.approved_hinges}) == len(self.approved_hinges)
        ):
            raise ValueError("审批后的备件一货号最多一行")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> HingePicklist:
    try:
        return HingePicklist.model_validate(values)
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
    model = HingePicklist.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
