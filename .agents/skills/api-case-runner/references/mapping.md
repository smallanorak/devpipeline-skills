# 用例 → 接口的自动匹配

人问"这条用例该调哪个接口"，答案本来就在后端代码里。这一页说明怎么抽出来、怎么打分、以及什么情况下必须承认"匹配不到"。

## 索引怎么建

| 代码里的东西 | 抽成什么 |
| --- | --- |
| `@RestController` / `@Controller` | 类级基础路径（`@RequestMapping("/calculation/invoice")`） |
| `@GetMapping` / `@PostMapping` / `@PutMapping` / `@DeleteMapping` / `@PatchMapping` / `@RequestMapping(method=…)` | 方法级路径 + HTTP 方法（拼接类级路径） |
| `@ApiOperation("查询兑现单分页列表")` / `@Operation(summary=…)` / 方法上的 Javadoc | 接口中文语义（首行 + 说明行） |
| `@RequestParam("pageNum")` | 查询参数名（拼进 URL） |
| `@PathVariable("id")` | 路径变量（保留占位，值来自 Data 列） |
| `@RequestBody InvoiceDTO` | 请求体骨架（回仓库扫 `InvoiceDTO` 的字段） |

一个方法可能同时有 `@ApiOperation` 和 Javadoc，取有内容的那个；两个都没有的接口仍进索引，只是只能靠路径与英文词匹配，分数天然偏低。

## 打分维度

| 维度 | 权重 | 说明 |
| --- | --- | --- |
| 中文描述相似度 | 0.50 | 接口描述与「用例名 + 描述 + 步骤 + 预期」的中文二元组重合度；这是主信号 |
| 英文词重合 | 0.18 | 路径段、方法名拆词与用例里英文词的重合 |
| 路径段命中 | 0.12 | 用例文本里出现 `invoice`/`menu` 这类路径词 |
| 请求方法意图 | 0.10 | 查询/列表/详情 → GET，提交/新增 → POST，删除 → DELETE；用例没写动词时偏向 GET |
| 跨语言同义桥接 | 0.10 | 「英文菜单」↔ `content-language`、「导出」↔ `export`、「列表」↔ `list` 等固定词表 |
| 显式 URL | 满分 | 用例里写了 `GET /a/b/detail` 直接命中，不再算分 |
| 意图相反惩罚 | ×0.6 | 只读用例不会被派到 `POST /save` 这类会改数据的接口 |

## 输出怎么读

每条映射给出：

```json
{"case":"TC-001","method":"GET","url":"…/invoice/list","score":0.70,
 "detail":{"descHit":["查询","兑现单","列表"],"pathHit":["invoice","list"],"methodIntent":"GET"},
 "alternatives":[{"url":"…/invoice/page","score":0.42}],"review":false,"unmapped":false}
```

- `score ≥ 0.45` 且唯一明显领先 → 直接执行。
- `review:true` → 先看 `detail.descHit` 命中的词对不对，再看 `alternatives` 里的候选是不是更像。能定就定，不能定判阻塞。
- `unmapped:true` → 分数过低或类型为 UI。**不发请求**，判「阻塞：无接口可映射」。

## 必须承认匹配不到的情况

1. 用例写成「验证功能正常」这类没有领域词的句子——信息不足，不是 bug。
2. 纯 UI 步骤：打印预览、水印、拖拽排序、样式校验。
3. 后端不是 Java/Spring（Python/Go/纯 XML 路由），索引为空。
4. 一个动作对应多步链路（先建单再提交、先审批再查询状态）——当前每条约用例只生成一个请求，多步要按 `requests` 数组手工补。

前三种情况判阻塞并在 `text` 里写明原因，比硬凑一个接口跑出"通过"诚实得多。

## 请求体与参数

- `@RequestParam` 全部拼进 URL，值留空或用 Data 列里 `key=value` 形式给的值。
- `@RequestBody` 的 DTO 字段扫出来生成骨架，值一律 `null`，由 Data 列补。**字段名能给，值不猜**——猜出来的值会污染环境数据。
- 断言从 Result 列抽：`a.b=值`、`code=200`、`HTTP 4xx`；抽不到的给基线 `status=200` 与 `code=200`。
- 业务响应里的 `status` 字段写作 `resp.status`，与 HTTP 状态码区分开（`run_plan` 支持剥掉 `resp.` 前缀再取值）。

## 索引的复用与失效

`api_index.json` 与仓库分支绑定。换分支、拉新代码后重扫，否则新接口匹配不到、已删接口会误匹配。索引与 plan 都是中间产物，不要提交进仓库。
