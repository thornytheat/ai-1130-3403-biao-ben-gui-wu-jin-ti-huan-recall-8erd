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


POLICY = "规范化制造商目录编码，保留同一型号的所有可核验库存货号。"
STAGE = "manufacturer_codes"


class HingesValueItem(TypedDict):
    code: StrictStr
    kg: StrictInt
    pitch: StrictInt
    sku: StrictStr
    stock: StrictInt


class ManufacturerCodes(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    model: StrictStr
    hinges: list[HingesValueItem]

    @model_validator(mode="after")
    def check_document(self) -> Self:
        if not (
            bool(self.model.strip())
            and len({x["sku"] for x in self.hinges}) == len(self.hinges)
        ):
            raise ValueError("型号必填且货号唯一")
        if not (all(x["sku"].strip() and x["stock"] >= 0 for x in self.hinges)):
            raise ValueError("备件货号非法或库存为负")
        if not (any(c.isascii() and c.isalnum() for c in self.model)):
            raise ValueError("原厂型号应至少含一个有效字符")
        if not (all(item["kg"] > 0 for item in self.hinges)):
            raise ValueError("备选铰链须有正承重额定值")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        super().__init__(STAGE + " 输入无效")
        self.stage, self.fields = STAGE, fields


def decode(values: Mapping) -> ManufacturerCodes:
    try:
        return ManufacturerCodes.model_validate(values)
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
    model = ManufacturerCodes.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
