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
