# 框架层工程化规格与链路验通（2026-12-15）

关键词：工程化、可跑、skill.json、pipeline.contract.json、check_engineering、位阶 S0/S1/S2、自包含、可执行闸、接口边、30 个 skill 全部在链路、framework_layer 五层、第4层决策三变量、前置三问、买卖决策层总装、决策路由、投资者匹配问卷、撒普14步、画像—标签匹配引擎、标签库 v0.1、anchor 挂靠、工作路径、skill 装载、junction、frontmatter。

起因：`mangofolio-valuation-framework` 的方法唯一源外置在插件缓存目录，质量门只是人写的 markdown checkbox，实跑件散在别的 skill 的 references 里——同一个 skill、同一套方法跑出 7.15–10.72 / 28.42 / 43–48 亿三套结果。用户裁定：**整个 skill 工程化搬过来，让整个流程可以跑，其他 skill 也是。**

## 三条硬规矩

1. **方法唯一源自包含**：`SKILL.md` 不得把 `plugins/cache`、`D:/workbuddy/`、`D:/内容输出/` 之类绝对路径当方法源。外部原件只登记在 `references/origin.md`（或 `material-source.md`）信源栏，本地副本才是指向对象。检查范围只针对 `SKILL.md`；origin 登记出处、案例记录「当时从哪取的尺」是允许的。
2. **质量门可执行**：凡是「没有 X 就不算跑过」，必须有 `scripts/` 下脚本判 PASS/FAIL。人写的勾可以自己打，脚本不会。
3. **实跑件归位**：实跑件放在自己 skill 的 `references/case-*.md`，别的 skill 引用用指针不复制正文。取尺顺序固定 **①本工作区已产出的实跑件 → ②skill 定义文件 → ③公式散件**，不许反；判据「这次要回答的问题，是不是已经有人用同一把尺回答过？」

## 六构件与位阶

六件：`SKILL.md`（方法唯一源）、`references/origin.md`（信源登记）、`assets/*.schema.json` 或 `references/*schema.md`（输出契约）、`scripts/*.py`（可执行闸）、`references/handoff-*.md`（接口契约）、`references/case-*.md`（验证层实跑件）。另有 `skill.json` 机器可读元信息与 `data/` 运行件。

位阶：`S0 skeleton`（清单不是方法）／`S1 method`（有方法信源，无可执行闸或结构化契约，可调用不算验通）／`S2 runnable`（六件齐，能验通）。骨架不是「跑过了」，只是「登记了」。

**唯一工作路径（用户 2026-12-15 裁定）**：`D:/claudework/investment-skills`。规格与契约在 `frameworks/`，框架唯一叙述 `frameworks/FRAMEWORK.md`；`D:/workbuddy/claudework` 只是 WorkBuddy 会话窗口，不是工程根，框架工程不往里写。

**装载（WorkBuddy 认到 skill 的两个硬条件，2026-12-15 补）**：① `SKILL.md` 第一块 frontmatter 必须有 `name`（= 目录名）与 `description`，其余字段（AIGC/metadata/slug 等）同块；不许 `name` 落在第二块、或 `name: ""`、或无 description。② 目录要出现在 `C:\Users\lj225\.workbuddy\skills\` 下——用 junction 指向工程原目录（不复制，方法唯一源仍在工程），脚本 `frameworks/scripts/mount_skills.py`（`--check` 只查）。2026-12-15 之前 26 个全部不合规（3 个 AIGC 块占 frontmatter、15 个 name 空无 description），当天已统一修复并全部挂载；新挂 skill 需重开会话/刷新才识别。

**位阶规则变更（用户 2026-12-15 裁定）**：「26 个 skill 要全部在链路上」。原「S0 不能作为链路节点」作废——`pipeline.contract.json` 的 chain 登记全部 26 个（2026-12-15 再加 `mangofolio-decision-variables`、2026-12-21 再加 `mangofolio-decision-router`、2026-12-23 再加 `mangofolio-investor-matching` 与 `mangofolio-profile-tag-matcher` 共 30 个），S0 以 `anchor` 挂靠所属 `framework_layer`，位阶照实标、缺件照列、不伪造接口边。体检按位阶分级验。「在链路上」≠「验通」。

**「在链路上」也 ≠「要串起来跑」（用户同日再次裁定）**：只有 8 条 `edges` 是真接口，`anchor` 只是归位挂靠点，不产数据流、无 upstream/downstream。15 个 S0 是 2026-06-06 同批 `node_type: memory` 的**独立认知卡**（契约 `standalone_cards`），不是各层「还差几个方法件」；其 `gaps` 只在升级 S2 时才是待补清单，不是链路欠账。宏观层挂靠的 3 张真实归属分别是公司层因子清单（mangofolio-data-driven-investor）、横切事件研判（mangofolio-fanli-analyzer）、跨行业长期主题（mangofolio-future-forecaster），已标 `layer_fit_note`。

## 链路与一条命令

`frameworks/pipeline.contract.json` 是唯一链登记表：30 个节点全部在链路上（S2 13 / S1 2 / S0 15），按五层 `framework_layer` 归位（宏观·指标与面板、行业·三线与结构、公司·三块认知层、落地买卖点·决策执行、横切·周期分析），8 条真实接口边。主链顺序：mangofolio-macro-view(取数) → mangofolio-macro-read(两层四问) →[A 给定条件包] mangofolio-industry-thesis(行业拆法) →[F 结构字段] mangofolio-industry-view(报告/分发)；mangofolio-industry-thesis →[B 周期位置/行业结构] mangofolio-company-cognition(三块总装) →[C 接口四条] ①mangofolio-flywheel-architecture / ②mangofolio-financial-valuation / ③mangofolio-trading-discipline；②的价值区间由 `mangofolio-valuation-framework` 六步实跑产出 →[D] mangofolio-financial-valuation；③ →[G] mangofolio-company-thesis(六字六层，决策执行层)。

```bash
python frameworks/scripts/check_engineering.py                 # 全量体检，出 ENGINEERING-REPORT.md
python frameworks/scripts/check_engineering.py --node mangofolio-macro-read
python frameworks/scripts/gate_runner.py --skill <skill目录>  # 通用质量门，读 skill.json 的 gate_rules
python frameworks/mangofolio-valuation-framework/scripts/validate_output.py <实跑件>
```

`check_engineering.py` 实际执行深度闸与通用闸（不是只编译），按位阶分级验，退出码 0 = 所有节点按位阶达标。当前结果：**链路 30 个节点全部有位置；S2 验通 13/13，S1 登记 2 个（mangofolio-company-thesis「六字还没到」、mangofolio-cycle-decision 周期状态机），S0 清单 15 个，接口边 8 条全落地，0 项待补。**

「让整个流程可以跑」的定义：不是有文档，是**有一条命令能验出哪一步没通**。

## 边界

工程规格不是投资方法，不改任何 skill 的方法正文，不替用户填立场、代价、认领。宏观层只交 cycle_position / chain_position / beneficiary，不产价格方向；估值层只交内涵价值区间，不产赔率、不定账户。

落点：`frameworks/ENGINEERING.md`、`frameworks/pipeline.contract.json`、`frameworks/scripts/check_engineering.py`、`frameworks/scripts/gate_runner.py`、`frameworks/ENGINEERING-REPORT.md`。

*（内容由 AI 生成，仅供参考，不构成投资建议）*
