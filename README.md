# AI 面试项目深挖助手

《大模型与 GenAI》课程设计。粘贴一段脱敏项目经历和目标岗位 JD，完成一轮文字面试，再查看优先练习任务和逐题复盘。

## V2 部署与最短路验收

从 GitHub 的 `v2` 分支新建独立的 Streamlit Community Cloud 应用，入口为 `app.py`，Python 选 3.12。V0、V1 的线上应用继续使用各自分支。

1. 在准备给 V2 使用的 Supabase 项目中，按顺序在 SQL Editor 执行：
   - [001_practices.sql](migrations/001_practices.sql) 创建练习表。如果该表已经存在，可安全重复执行。
   - [002_ability_cards.sql](migrations/002_ability_cards.sql) 创建能力卡表、索引和 RLS。
   - [003_seed_ability_cards.sql](migrations/003_seed_ability_cards.sql) 导入 22 张版本化能力卡。按卡片 ID 与版本避免重复导入。卡片 JSON 保留原始出处和许可元数据。
2. 在 V2 应用 Secrets 填 `DATABASE_URL`、`LLM_BASE_URL`、`LLM_API_KEY` 和 `LLM_MODEL`。配置格式见 [Secrets 模板](.streamlit/secrets.toml.example)。数据库配置指向执行了以上 SQL 的项目。
3. 使用覆盖「AI 工具测试、Agent 工具调用、同输入提示词对照、实际保存状态」的脱敏项目和 JD，开始练习。课内验收可完成首答及后续追问，再结束并复盘。
4. 在复盘页检查彩色下划线、右侧旁批、完整参考回答和「本题可复用要点」。当题目采用知识卡时，该区块会展示参考框架来源。
5. 按练习 ID 在 Supabase 核对 `data.phase = complete`、`data.review.review_revision = 2.0`，以及 `data.focuses` 中的 `retrieval.candidates` 与 `knowledge`。前者是检索候选 ID 和版本，后者是该题实际采用的卡片快照。无有效匹配时，`knowledge` 为空，依然可以基于项目与 JD 完成该轮。

检索从 Supabase 读取已发布且最新的卡片版本，使用中文二字词片段与英文词匹配，再按 JD 与项目的匹配度筛选候选。模型按题选择最多两张，使用卡片的能力与证据框架帮助分析，题干和参考回答仍从本轮材料和原答生成。候选人的输入仅保存在练习记录。

## 本地体验

建议使用 Python 3.12 或 3.13。在项目目录执行：

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
INTERVIEW_DEMO=1 python -m streamlit run app.py
```

点击「填入脱敏演示案例」后开始练习。演示使用魔镜项目的脱敏事实片段，题目与反馈是本项目编写的演示内容。每个考察点固定两道追问，便于走查题量上限。演示模式仅保留当前浏览器会话的数据。

## 配置真实模型与在线数据库

1. 在 Supabase SQL Editor 按上面的 V2 部署步骤执行三个 SQL 脚本。应用由服务端通过 PostgreSQL 连接访问，数据库表启用了 RLS。
2. 将 [.streamlit/secrets.toml.example](.streamlit/secrets.toml.example) 复制为 `.streamlit/secrets.toml`，填写以下配置。生产环境也可使用同名环境变量。
   - `DATABASE_URL` 填 Supabase PostgreSQL 连接串，可使用 Session pooler。连接串建议带 `sslmode=require`，密码中的 URI 保留字符需要百分号编码。
   - `LLM_BASE_URL` 填模型供应商的 OpenAI 兼容 API 根地址，例如以 `/v1` 结尾的地址。程序自动附加 `/chat/completions`。
   - `LLM_API_KEY` 填供应商密钥，`LLM_MODEL` 填可用模型 ID。
3. 执行 `python -m streamlit run app.py`，用脱敏材料测试出题、追问、复盘。在 Supabase 中确认练习的最后状态为 `complete`。应用使用一个带版本号的 PostgreSQL JSONB 记录存储每轮材料、考察点、问答和复盘，按记录原子更新。

## 私有部署与课程验收

1. 将应用代码和依赖放入 GitHub 私有仓库。密钥仅填入 Streamlit Cloud 的应用 Secrets。
2. 在 Streamlit Community Cloud 创建应用，入口填 `app.py`，高级设置中配置 Secrets，确认应用设为私有并邀请指定人员。
3. 用受邀账号验证可访问，用未获授权的会话验证访问限制。
4. 跑一轮正常完成、一轮提前结束、一轮两题各追问两次，记录实际问答与截图。刷新网页应回到准备页，数据库应继续保留此前提交的数据。使用脱敏输入，真实面试原题与应用生成题分别标识。

业务流程与模型输出校验可通过 `python3 -m unittest discover -s tests -v` 检查。线上验收需要实际的模型、数据库与私有部署配置。

## V3 题库部署与验收

1. 从 GitHub 的 `v3` 分支新建独立 Streamlit 应用，入口为 `app.py`，Python 选 3.12。填写现有四项 Secrets。
2. 在 V3 对应 Supabase 项目执行 [004_question_bank.sql](migrations/004_question_bank.sql)。如果是新项目，先按顺序执行 001、002、003。能力卡是题库的外键依赖。
3. 从左栏进入题库。直接搜索「风险取舍」应匹配两题，搜索「拍照」应匹配两题。选择「验收判断」再搜「问题定位」时应匹配一道。
4. 打开详情，检查考察要点、回答思路和默认折叠的参考答案。返回列表后检查筛选与搜索词。详情页仅供阅读。

题库的方案见 [V3 PRD](V3%20产品需求文档.md)。本地 V2 演示模式没有 Supabase 连接，题库页会提示配置数据库。
