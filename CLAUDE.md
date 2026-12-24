# CLAUDE.md — InvestBrain

## 项目概述

**定位**：投资第二大脑，有经验投资者的纪律自主工具

**核心问题**：解决投资者"知行合一"问题 — 被叙事带着走，操作没纪律，事后后悔

**目标用户**：有投资经验的老客户，需要纪律锚点和行为审计

**交付形式**：MCP Server + Skill 包，能被 Agent 调用

---

## 核心能力

1. **想法记录** — 用户说一句话，AI解析+关联历史+生成卡片
2. **投资知识RAG** — 大师思想检索问答（GraphRAG + 向量检索）
3. **记忆系统** — 用户画像、历史决策、行为模式挖掘
4. **提醒触发** — 价格/时间/条件监控，支持飞书/钉钉/Bark 多通道推送
5. **行为模式挖掘** — 自动发现投资者的偏差模式

---

## 技术栈

- **框架**：MCP Server（FastMCP）
- **知识库**：混合方案（知识图谱 + 向量检索）
- **数据源**：AKShare（免费）+ Tushare
- **LLM**：DeepSeek / OpenAI / Anthropic 多 provider 路由（默认 deepseek-chat + deepseek-reasoner 按场景自动选）
- **数据库**：SQLite（记忆库、行为模式库）

---

## 项目结构

```
invest-brain/
├── src/
│   ├── mcp_server/        # MCP Server 主入口
│   │   ├── server.py      # 主入口
│   │   ├── scheduler.py   # APScheduler 定时任务
│   │   ├── price_checker.py  # 启动时价格检查
│   │   ├── notifier.py    # 通知分发（多通道）
│   │   ├── tools/         # MCP Tools
│   │   │   ├── thought_tools.py   # 想法记录
│   │   │   ├── rag_tools.py        # 投资 RAG
│   │   │   ├── memory_tools.py     # 记忆系统
│   │   │   ├── reminder_tools.py   # 提醒系统
│   │   │   ├── pattern_tools.py    # 行为模式
│   │   │   ├── report_tools.py     # 周报/月报
│   │   │   ├── roundtable_tools.py # 大师圆桌
│   │   │   ├── coaching_tools.py   # 情景教练
│   │   │   ├── user_knowledge_tools.py # 用户知识库
│   │   │   ├── user_tools.py       # 用户画像/活跃
│   │   │   ├── broker_tools.py     # 券商交割单导入
│   │   │   └── notifier_tools.py   # 通知配置
│   │   ├── datasources/   # 数据源
│   │   │   ├── akshare_datasource.py
│   │   │   └── tushare_datasource.py
│   │   ├── knowledge/     # 知识库
│   │   │   ├── vector_store.py  # Chroma 向量存储
│   │   │   └── graph_client.py  # 图存储客户端
│   │   ├── memory/        # 记忆存储
│   │   │   └── store.py
│   │   ├── patterns/      # 行为模式挖掘
│   │   │   ├── detector.py
│   │   │   ├── analyzer.py
│   │   │   └── report.py
│   │   └── llm/           # LLM 客户端
│   │       ├── deepseek_client.py
│   │       ├── llm_router.py
│   │       ├── providers.py
│   │       ├── local_model.py
│   │       └── routes.py
│   ├── skills/
│   │   └── investment_skill/  # Skill 包
│   │       ├── handlers/       # Skill Handlers
│   │       │   ├── idea_handler.py
│   │       │   ├── rag_handler.py
│   │       │   ├── memory_handler.py
│   │       │   ├── reminder_handler.py
│   │       │   ├── master_handler.py
│   │       │   └── orchestrator_handler.py
│   │       ├── skill.yaml
│   │       └── pyproject.toml
│   └── patterns_cli.py    # CLI 工具
├── app/                  # Next.js 营销站（Vercel 部署）
├── data/
│   ├── knowledge/         # 知识库
│   │   └── vectors/      # 向量索引（Chroma）
│   ├── graph/            # 知识图谱
│   │   ├── masters/     # 16位大师 JSON
│   │   ├── concepts/    # 5个概念 JSON
│   │   └── relations/   # 关系 JSON
│   ├── memory/           # 用户记忆
│   │   ├── memory.db     # SQLite
│   │   ├── decisions/    # 决策历史
│   │   ├── patterns/     # 行为模式
│   │   └── user_profile/ # 用户画像
│   ├── cards/            # 想法卡片
│   ├── reminders/        # 提醒条件
│   └── config/           # 配置文件
│       └── webhook.json  # 通知 WebHook
├── docs/                # 项目文档（被 .gitignore 全忽略，本地保留）
└── .neat-freak/         # neat-freak 收尾报告
```

---

## 当前状态

**阶段**：Phase 6 完成 + 桌面端已上线，核心功能可用

**已完成**：
- ✅ MCP Server（64个工具，14 个工具组）
- ✅ DeepSeek LLM 集成
- ✅ Tushare/AKShare 数据源
- ✅ 行为模式挖掘 MVP
- ✅ 多通道通知（PushPlus/飞书/钉钉/Bark）
- ✅ A股券商交割单 CSV 导入（解析+SQLite 入库）
- ✅ 情景教练（Coaching）
- ✅ 用户知识库（User Knowledge）
- ✅ 桌面客户端（Tauri 壳 + 本地 sidecar，`%APPDATA%\InvestBrain\data`）
- ✅ 线上试聊页（Vercel：invest-brain-mocha.vercel.app）

**待完成**：
- ⏳ 云端周报/月报（AI 生成）
- ⏳ 跨设备数据同步
- ⏳ 用户认证系统

---

## 启动方式

```bash
cd src/mcp_server
pip install -r requirements.txt
python server.py
```

---

## 决策规则

- 不做交易执行
- 不做收费投顾
- 用户数据本地存储，不上传云端
- 工具定位是"镜子"和"纪律锚点"，不给建议
- 不锁定单一 LLM 供应商（多 provider 路由）
