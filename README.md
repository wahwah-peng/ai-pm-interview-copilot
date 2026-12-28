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

## V4 登录、历史练习与错题本部署

从 v3.0 建立的 v4 分支部署独立应用。先保留 V0–V3 的应用及标签。

### 1. 创建正式测试账号

在 V4 数据库所属 Supabase 项目打开 **Authentication → Users → Add user → Create new user**，填你确定的测试邮箱和独立密码，并确认邮箱。原型的 test@example.com / DemoV4! 仅是静态示例。正式账号密码不提交仓库，也不需要填 Streamlit Secrets。登录页面输入邮箱与密码即可。按同样方式创建第二账号用于权限验收。

### 2. 数据库迁移与历史绑定

先确认同一数据库已执行 001–004，然后在 Supabase SQL Editor 执行：

1. [005_v4_accounts_and_mistakes.sql](migrations/005_v4_accounts_and_mistakes.sql) 创建归属字段、错题表和登录用户 RLS 策略。数据库连接应使用 Supabase 控制台的 postgres Session pooler 连接，服务端每个应用事务会先切换到 authenticated 角色。
2. 先查询 SELECT count(*) FROM public.interview_practices WHERE owner_id IS NULL; 留存迁移前数量。
3. 复制 [006_bind_legacy_to_test_account.sql](migrations/006_bind_legacy_to_test_account.sql) 到 SQL Editor，将 REPLACE_WITH_TEST_ACCOUNT_EMAIL 改成刚创建的实际测试邮箱。执行后只绑定尚未归属的旧记录，保留已归属记录。可以安全重跑。执行完确认缺少归属的记录为 0，并核对测试账号的历史数量。
4. 本方案继续用 PostgreSQL 服务端连接，不依赖 Data API。旧版本应用还在使用时可能继续产生无归属记录，它们不会被 V4 其他账号看到；需要归档时再次对明确属于测试账号的旧记录执行迁移。

### 3. Streamlit Secrets

保留原有四项，增加以下三项。SUPABASE_URL 和公开 key 来自同一项目的 Settings → API Keys / Connect。优先使用 publishable key，旧版 anon public key 也可用于 Auth。这里不使用 service_role key。

    SUPABASE_URL = "https://实际项目引用.supabase.co"
    SUPABASE_PUBLISHABLE_KEY = "实际 publishable key 或 anon public key"
    TEST_ACCOUNT_EMAIL = "刚创建的测试邮箱"

DATABASE_URL 必须属于该 Auth 项目。测试账号新练习记录为 test，历史绑定记录为 test_legacy，其他账号为 practice，供未来分析时排除测试样本。

### 4. 最短路径与权限验收

- 登录测试账号，打开历史练习，查看迁移的已完成复盘及未完成记录。
- 从完成复盘收录，确认能力维度、具体能力、本题问题、改进建议和原句引用。旧复盘不含完整字段时可以手动确认。
- 在错题本按维度、具体能力、解决进度及关键词检索。保存笔记，标记已解决，重新登录后核对，再改回待解决。
- 同一道已回答题重复收录只保留一条有效记录。移出时确认，返回列表可撤销；原练习保留。
- 登录第二账号，历史与错题应为空。其新练习只属于本人。直接尝试提交测试账号的练习或错题 ID 时，RLS 应拒绝读取或修改。
- 登录后生成一轮新练习，核对 owner_id，完成复盘后加入错题本。题库沿用 V3。
- 退出会清空会话内个人状态。浏览器刷新后可能需要重新登录；账号下已提交的数据可重新查询。

历史和错题的浏览筛选与详情切换在组件内进行，写入仍由服务端按验证后的身份处理。并发更新使用版本号，冲突后保留输入并提示重开条目。真实 Auth、数据库迁移和权限效果以线上验收为准。


### 配置名称兼容与脱敏诊断

SUPABASE_URL 也接受 NEXT_PUBLIC_SUPABASE_URL；SUPABASE_PUBLISHABLE_KEY 也接受 NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY。同时填写时优先使用无前缀且非空的值。应用启动缺配置时只显示缺少的字段名称，不显示配置值。TEST_ACCOUNT_EMAIL 用于标识测试数据，不是登录依赖。

### V5.0 能力体系与考察标准

V5 从 v4 的 a3ecb95 开始。题库、错题收录和模拟面试读取数据库中的同一能力定义。
能力体系版本为 2，包含 5 个维度、23 项具体能力。22 张旧场景卡保留，新增 9 张仅 V5 使用的检索卡。
原 133 道 GitHub 来源题已逐题建立标准，其中 1 道重复的 B/C 端差异题在 V5 标准中停用，
其原始数据及来源仍保留，来源在主条目中合并展示。另为 V3 的 3 道演示题补标准。
原始表包含演示题时，预期为 136 条标准，135 条已发布、1 条停用。
这是 AI 辅助逐题审查的结果，独立人工抽审和真实模型效果需要部署后确认。

#### 数据库迁移

在与 V4 相同、已经导入 133 道题的 Supabase 项目中操作。

1. 打开 SQL Editor。若未执行 007，先运行 migrations/007_github_questions.sql。
2. 将 migrations/008_v5_capability_standards.sql 的完整内容执行一次。
3. 预期返回 published 135、retired 1。如果 V3 的三道演示题本来就不存在，则为 published 132、retired 1。
4. 如果提示缺少 133 道 GitHub 题，整个迁移会回滚。请确认打开的是此前导入题库的项目。
5. 008 可重复执行，同版本已有标准不会被覆盖。以后修改标准时新增标准版本。
6. 在 Streamlit 测试应用选择 GitHub v5 分支，入口和 Secrets 沿用 V4 配置。

迁移新增标准、能力定义及 V5 专用检索卡，保留练习、复盘、错题和原题。
V4 使用的 ingest 检索条件继续有效。当前发布标准及 V5 检索读取新表。
缺少 008 时，V5 页面会提示检查迁移，请先完成迁移再验证应用。

#### 最短路验收

- 题库选择 AI 专项能力，再选择 AI 基础概念，搜索 GRPO。应展示知识解释题、主要能力、考察要点和证据要求。
- 选择通用产品能力／岗位理解与匹配判断，检查求职动机题。它应与表达能力、AI 基础概念分别归类。
- 搜索 B 端，确认两道同义差异题仅显示一个主条目，来源含被合并条目的链接和原定位。
- 任选一题查看参考答案性质、可接受的不同答法和标准版本。
- 打开旧练习的原复盘、旧错题，核对内容、已解决状态与原能力名称仍保留。
- 新建一轮练习，至少回答一道题后结束复盘并收录错题。新错题分类来自同一能力体系，可手动确认。
- 用另一个账号检查个人练习和错题的隔离。
- 在练习的 data.focuses 中检查 standards。matched 时应保存标准 ID、版本、考点、证据和能力定义。
  no_relevant_standard 表示本轮没有采用合适标准，不能把它记录成 RAG 已命中。

可以在 SQL Editor 核对标准数量和缺项。

```sql
SELECT status, count(*)
FROM public.interview_question_standards
WHERE framework_version = 2 AND standard_version = 1
GROUP BY status;

SELECT question_id, primary_ability, data->>'question_type' AS question_type,
       data->'points' AS points, data->>'review_note' AS review_note
FROM public.interview_question_standards
WHERE framework_version = 2
ORDER BY question_id;

SELECT s.question_id
FROM public.interview_question_standards s
LEFT JOIN public.interview_capabilities a
  ON a.ability_id = s.primary_ability AND a.framework_version = s.framework_version
WHERE s.status = 'published'
  AND (a.ability_id IS NULL OR jsonb_array_length(s.data->'points') NOT BETWEEN 2 AND 4);
```

最后一个查询预期为 0 行。后续调整标准不会自动改写已经保存的练习快照。
V5.1 的证据核对式复盘、V5.2 的出题策略及 V5.3 的追问决策将分别迭代。
