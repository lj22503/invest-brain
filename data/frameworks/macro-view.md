# 宏观体检报告 · Macro View Report（宏观产出层）

`frameworks/mangofolio-macro-view/SKILL.md`（177 行）。与 `mangofolio-macro-read` 分工：**mangofolio-macro-read 是"怎么解读任意宏观材料"的内部方法论，本 skill 是"读仪表盘真实数据、做成可发布成品"的表达层**。一次运行交付一份 PDF / MD / HTML 成品文件，格式由用户选，不把 JSON / 中间文件当用户交付物。

## 三条数据纪律

不许把读数抄进 skill 或模板当方法（数值是易耗品）；不许用旧读数出新报告（宏观是月度节拍，差一期就是另一回事）；不许写没有证据的判断（每条结论至少一个当期读数支撑）。唯一数据入口是公开 raw 的 `all_indicators.json`，优先跑 `scripts/fetch_dashboard.py`，取数后先核 `meta.status`、`meta.data_date` 距今多久、`changes.previous_date` 是否存在——没有对比基准就写"本期无对比基准"，不硬造变化。

## 四问判定与矛盾解剖

四问：中国经济在扩张还是收缩（三个 PMI + 剪刀差 + 社融）；外部世界在变好还是变坏（ISM + CPI + 联邦基金利率）；钱在往哪流（中美 10Y 利差 + USD/CNH + DXY）；市场在恐慌还是平静（VIX + MOVE + 高收益债 OAS）。每条结论三件套：一句话判断 + 支撑读数（带 as-of）+ 矛盾时采信说明。硬约束如"剪刀差为负就必须写企业资金没有明显活化""利差不等于资金流，看汇率实际方向""北向已停披露不当独立证据"。

三处固定矛盾用 **TRIZ 五层解剖**（各自目的 / 传导机制 / 还有什么同时作用 / 矛盾揭示什么 / 采信判断）：核心 PCE vs CPI（目的分离，采信 CPI 读物价压力）、PPI vs PMI（时间+层级分离，采信 PMI 定总量方向）、DXY vs USD/CNH vs 黄金（条件分离，采信汇率实际方向读资金压力）。**采信是分工，不是砍掉一个**。走链最多 4 跳，缺数就写"链条断在此处"，不往下推。

`report.json` 必填 `headline` / `cards` / `lens` / `changes` / `boundary`，缺 `boundary` 脚本拒绝导出。

## 输出纪律

成品感：排版干净、能直接发布，不出现"后端/人工复核/账本/JSON"等内部词。先结论后材料；直白陈述、不用文学化比喻、禁"最深一刀/最疼一下/伤口/愈合/含金量/杀伤力"；术语第一次出现翻成生活语言；给不确定就明说"这条链 3 跳，第 2 跳我没证据"；一图一观点、不用 emoji；边界声明不可省。判断留痕（1-3 条核心判断进 `data/ledger.jsonl`）默认不做，用户明确要才写，不进成品正文。

## 实跑状态与接口

2026-12-15 现场取数成功（`data/readings-20261215.json`，status=success、data_date=2026-12-14、20/22 覆盖、fresh，08:03 重跑），作为 `mangofolio-macro-read/references/case-03-indicator-20261215.md` 指标类实跑的数据源与"给定条件包"的 as_of。**两处工具↔规则接口缺口 2026-12-15 已在 `scripts/fetch_dashboard.py` 工具侧修掉**：①上游 raw 无 `cn_10y_yield`（不是 WATCH 漏取，`meta.missing_factors` 已标 `cn_us_spread`），现由 `checks.evidence_gaps` / `derived_gaps` 显式报出；②`changes.top` 里滞后的美国 ISM PMI（2025-09-02，早于窗口 15 个月）现由 `checks.date_flags` / `stale_flagged` 标出月份差，**只标记不剔除**，`top` 六项内容不变。取数后核 `checks` 已写进 `SKILL.md` 第一步，字段说明见 `references/data-dictionary.md` 第八节。修复前后 `readings` / `meta` / `overview` / `signal` / `changes.top` 完全一致，只多 `checks` 段。仍未触及：`gold_spot` / `wti_oil` 单位未登记、无 36 期序列与预期值。

下游：`mangofolio-macro-read/references/handoff-to-industry.md` 把本层读数压成给 `mangofolio-industry-thesis` 的给定条件包，三项主内容是周期状态 / 传导位置 / 受益行业（2026-12-15 裁定），**本层不产价格方向**；`mangofolio-cycle-decision` 按接口契约只读继承信源质量。

## 出处与边界

一手源 `frameworks/mangofolio-macro-view/SKILL.md`；配套 `references/data-dictionary.md`、`judgment-rules.md`、`report-content-schema.md`、`judgment-ledger.md`、`distribution.md`，脚本 `fetch_dashboard.py` / `build_report.py` / `due_today.py`。不荐股、不给买卖、不给仓位、不预测涨跌、不承诺收益；不写死任何指标数值、阈值、权重。本报告由 AI 生成，仅供参考，不构成投资建议。
