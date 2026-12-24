# AI 面试项目深挖助手

《大模型与 GenAI》课程设计。粘贴一段脱敏项目经历和目标岗位 JD，完成一轮文字面试，再查看优先练习任务和逐题复盘。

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

1. 在 Supabase SQL Editor 执行 [建表脚本](migrations/001_practices.sql)。应用由服务端通过 PostgreSQL 连接访问，数据库表启用了 RLS。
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
