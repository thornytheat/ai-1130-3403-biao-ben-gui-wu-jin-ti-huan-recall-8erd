from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import TypedDict


POLICY = "使用互易排名融合渠道，保留每个货号的渠道证据且不重复计数。"
STAGE = "channel_union"


class MountHitsValueItem(TypedDict):
    distance: StrictInt
    sku: StrictStr


class ChannelUnion(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    maker_hits: list[StrictStr]
    mount_hits: list[MountHitsValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            len(set(self.maker_hits)) == len(self.maker_hits)
            and len({x["sku"] for x in self.mount_hits}) == len(self.mount_hits)
        ):
            raise ValueError("单一渠道不能重复货号")
        if not (all(row["distance"] >= 0 for row in self.mount_hits)):
            raise ValueError("安装偏差不可为负")
        if not (all(g.strip() for g in self.maker_hits)):
            raise ValueError("原厂召回的备件货号不可为空")
        if not (all(bool(row["sku"]) for row in self.mount_hits)):
            raise ValueError("几何候选应绑定明确货号")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ChannelUnion:
    try:
        return ChannelUnion.model_validate(values)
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
    model = ChannelUnion.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
