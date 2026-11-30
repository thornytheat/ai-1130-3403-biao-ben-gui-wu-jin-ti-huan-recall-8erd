# 标本柜五金替换召回 · 业务规格

精确品号和尺寸近邻分开召回，融合后重新通过负载、孔距和批次可用过滤。

自然史库房修复师使用 `result.decision` 处理带孔距和柜门负载的铰链更换单。最终交付为同柜门匹配并附渠道覆盖的备件挑选清单。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### manufacturer_codes

规范化制造商目录编码，保留同一型号的所有可核验库存货号。

输入字段 `model`、`hinges`。
  
对账字段 `maker_hits`、`canonical_code`。

### mount_neighbors

按柜体孔距搜索容差范围，距离相同用货号确保复算顺序。

输入字段 `hinges`、`pitch`、`tolerance`。
  
对账字段 `mount_hits`、`range_mm`。

### channel_union

使用互易排名融合渠道，保留每个货号的渠道证据且不重复计数。

输入字段 `maker_hits`、`mount_hits`。
  
对账字段 `hinge_union.0.sku`、`hinge_union.0.channels`、`hinge_union.1.sku`。

### load_approval

排序前硬性验算孔距、柜门载荷和在库数量，记录首个不符项。

输入字段 `hinge_union`、`hinges`、`door_kg`、`pitch`、`tolerance`。
  
对账字段 `approved_hinges.0.sku`、`approved_hinges.0.reserve_kg`、`blocked_hinges.0.reason`。

### hinge_picklist

签发指定容量的拣货清单；无合格货号则生成备件采购工单。

输入字段 `approved_hinges`、`blocked_hinges`、`limit`。
  
对账字段 `decision`、`handoff.pick.0.sku`、`handoff.desk`、`handoff.release_checks.0.shop_checks`、`handoff.release_checks.1.shop_checks`。

## 发布差异单

`compare`（CLI `compare <原单据> <修订单据>`，HTTP `POST /api/compare`）从现有入口各自重放两份单据，复用以上决策阶段，最终只交出一张发布差异单 `action`。差异单不重复列出未受影响的阶段内容，只给出库房要执行的发布动作：

- `withdraw` —— 原单已备料、更正后不再领用，须撤回库房；每项原因记于 `withdraw_reasons`，取值为 `load-exceeds-rating`（额定不足作废）、`capacity-trim`（仅超出清单容量、仍可供别处）或 `no-longer-approved`。
- `keep` —— 两单都在拣货位、仍可领用。
- `substitutes` —— 更正后替补进入拣货的货号。
- `compatible_only` —— 编码更正后与目录只剩尺寸近似、只能按兼容件列明的货号；曾属原厂渠道而现已失去原厂身份的列入 `brand_voided`。
- `voided` —— 承重规则更新后原先放行、现额定不足而作废的货号。额定不足的件不得出现在 `keep` 或 `substitutes`；未获替补的缺口写入 `purchase_handoff` 交接采购。

`outcome` 结合替补是否齐全（`substitutes_complete`）与已备料状态（`prepared`）裁决：

| outcome | 条件 |
| --- | --- |
| `no-change` | 无撤回、无替补、无作废 |
| `issue` | 原单未备料，整单换发 |
| `recall-and-source` | 已备料但无一可发，整单撤回并转采购 |
| `swap` | 已备料、有坏件且替补齐全，只替换坏件 |
| `swap-and-source` | 已备料、有坏件但替补不全，替换后采购 |
| `trim` | 仅因清单容量缩减退回，仍可领用 |
| `relabel` | 仅原厂身份失效，按兼容件改标签发 |
| `augment` | 已备料但更正后新增替补拣货，原领用依据保留并追加 |

重复执行同一份更正目录时，撤回名单与可领名单保持一致。
