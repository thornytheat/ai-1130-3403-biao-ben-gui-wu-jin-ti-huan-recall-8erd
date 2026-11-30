> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 标本柜五金替换召回

自然史库房修复师用它处理带孔距和柜门负载的铰链更换单，取得同柜门匹配并附渠道覆盖的备件挑选清单。精确品号和尺寸近邻分开召回，融合后重新通过负载、孔距和批次可用过滤。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m hinge_recall.cli recall-hinges --summary
docker compose exec -T app python -m hinge_recall.cli recall-hinges --case exception --summary
docker compose exec -T app python -m hinge_recall.cli inspect manufacturer_codes
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18282/docs`


调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

运行 `compare <原单据路径> <修订单据路径>` 可以得到变更阶段和业务交接动作。HTTP 可将两份单据作为 `original` 和 `amendment` 提交给 `/api/compare`。

两个入口都用同一套决策阶段各自重放原单据与更正单据，只交出一张发布差异单（`action`）：

- `withdraw`：已备料但更正后不再领用、须撤回库房的货号，原因见 `withdraw_reasons`；
- `keep`：两单都在拣货位、仍可领用的货号；
- `substitutes`：更正后替补进入拣货的货号；
- `compatible_only`：编码更正后只剩尺寸近似货号、只能按兼容件列明的货号；其中失去原厂渠道的列入 `brand_voided`，原厂身份随之失效；
- `voided`：承重规则更新后原先放行、现额定不足而作废的货号；未获替补的缺口写入 `purchase_handoff`，交付采购。

`outcome` 结合替补是否齐全（`substitutes_complete`）与已备料状态（`prepared`）给出裁决：未备料整单换发；已备料且替补齐全只替换坏件；替补不全则替换后采购；无一可发时整单撤回并转采购。同一份更正目录重复执行两次，差异单保持一致。

[业务规格](docs/SPEC.md)
