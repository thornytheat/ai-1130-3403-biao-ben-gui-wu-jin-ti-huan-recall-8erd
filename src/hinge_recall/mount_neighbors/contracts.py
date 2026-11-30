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


POLICY = "按柜体孔距搜索容差范围，距离相同用货号确保复算顺序。"
STAGE = "mount_neighbors"


class HingesValueItem(TypedDict):
    code: StrictStr
    kg: StrictInt
    pitch: StrictInt
    sku: StrictStr
    stock: StrictInt


class MountNeighbors(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    hinges: list[HingesValueItem]
    pitch: StrictInt
    tolerance: StrictInt

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (self.pitch > 0 and self.tolerance >= 0):
            raise ValueError("孔距应为正且容差非负")
        if not (len({x["sku"] for x in self.hinges}) == len(self.hinges)):
            raise ValueError("查询孔距的货号不得重复")
        if not (all(record["sku"] for record in self.hinges)):
            raise ValueError("几何召回目录需能按货号回查")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> MountNeighbors:
    try:
        return MountNeighbors.model_validate(values)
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
    model = MountNeighbors.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
