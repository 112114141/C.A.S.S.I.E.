# openJiuwen 社区反馈草案（issue / PR）

> 状态：**已提交（2026-12-17）**。GitHub 官方组织 `openJiuwen-ai/agent-core`（默认分支 develop）：
> - Issue #4005 → https://github.com/openJiuwen-ai/agent-core/issues/4005
> - PR #4006 → https://github.com/openJiuwen-ai/agent-core/pull/4006
> （AtomGit 为镜像仓 https://atomgit.com/openJiuwen/agent-core；如需在 AtomGit 同步，可复用同一正文。）
> 环境：openjiuwen **0.1.22**（已对照官方仓 HEAD `6b29a03` 核对）｜ Python 3.12.10 ｜ Windows 10 ｜ 模型走 OpenAI 兼容网关。
>
> **范围与状态（重要）**：本文只覆盖与 CASSIE **强相关**的 agent-core **#4005 / #4006** 两条（多事件资源串号 / ToolCard 命名）。宿主运行时 4 条（agent-gateway #1313/#1318、jiuwenswarm #16112/#16138）属**环境相关**，见 `ecosystem/ecosystem_report.md §2.2` 脚注，此处不重复。以上两条**均为 OPEN，处于维护者审核中，未合并、未声称已采纳**。

## 一、Issue 草案：两个会让 agent 串号/直接报错的行为

**标题**：`Runner.resource_mgr` 同名资源静默复用上一次注册的实例；非主线程直接 `run_agent` 报 no current event loop

### 现象 1：同名 workflow / tool 命中上一次实例（第二个事件只剩 3 步）

复现方式：在同一个进程里连续跑两次 `WorkflowAgent`，两次都用相同 `WorkflowCard.id` 与相同工具名。

观察到的日志与结果：

```
ERROR runner:resource_manager.py  add resource failed ... error='resource already exist'
INFO  common:workflow_controller.py  Found workflow from resource_mgr: True
```

- `add_workflows` 打印 “Successfully added” 但实际沿用第一次注册的对象；
- 第二次事件里 workflow 节点仍是第一次的闭包，**轨迹写进了已经结束的事件**，新事件只剩编排器自己的 3 步；
- 工具同理：`add_tool` 同名不覆盖，模型调用打到上一次事件的 `run` 对象上，数值看似正常但审计对不上。

期望：`add_tool` / `add_workflow` 对同名资源要么显式抛错，要么提供 `refresh=True` 这类明确覆盖语义（`add_tool` 已有
`refresh` 参数，`add_workflows` 没有对应入口），并在文档里提示「资源表是进程级单例，重复事件应使用唯一 id 或显式释放」。

当前 workaround（已在 CASSIE 落地）：每次事件给 workflow/agent id 加随机后缀 + 跑完
`remove_workflow` / `remove_agent`；工具注册用 `add_tool(..., refresh=True)`。

### 现象 2：非主线程调用 `Runner.run_agent` 直接抛错

在 `threading.Thread` 里调用 `Runner.run_agent(...)`（不自己建 loop）时报：

```
RuntimeError: There is no current event loop in thread 'Thread-1 (_run)'.
```

期望：`run_agent` 在无 current loop 时给出可读提示（例如「请在事件循环内调用，或用 Runner 的同步入口」），
或在文档说明必须自备 loop。

workaround：常驻 daemon loop + `run_coroutine_threadsafe`（CASSIE 的 `backend/app/agents/runtime.py`）。

### 最小复现

```python
import threading
from openjiuwen.core.runner.runner import Runner
from openjiuwen.core.application.workflow_agent import WorkflowAgent, WorkflowAgentConfig
# flow 见 CASSIE 仓库 backend/app/agents/flow.py（start→stage→end 三节点即可）

def run_once(tag):
    flow = build_flow(flow_id="same_id")          # 两次都用同一个 id
    agent = WorkflowAgent(WorkflowAgentConfig(id="same_agent", description="demo"))
    agent.add_workflows([flow])
    print(tag, Runner.run_agent(agent, {"query": "run"}))   # 第二次命中旧实例

t1 = threading.Thread(target=run_once, args=("first",)); t1.start(); t1.join()
t2 = threading.Thread(target=run_once, args=("second",)); t2.start(); t2.join()
```

## 二、PR 草案：ToolCard 文档补充「name 必须 ASCII」

**类型**：文档补充（docs only）。

**改动理由**：ToolCard 的 `name` 直接作为函数名下发给模型网关。中文名会被网关拒绝：

```
502 Function name must contain only a-z, A-Z, 0-9, underscores and dashes
```

而当前文档只说明 `name` 是「工具名称」，没有约束提示，容易在中文项目里踩坑（CASSIE 第一版就是这样失败的）。
建议在 ToolCard / LocalFunction 的字段表补一行：`name` 仅允许 `[a-zA-Z0-9_-]`，中文描述请写 `description`。

**示例片段**（CASSIE `backend/app/agents/tools.py`）：

```python
LocalFunction(
    card=ToolCard(id="read_venue", name="read_venue",      # ASCII，模型看到的就是这个名字
                  description="读取场所与本层人群：场所名、楼层、区域数、在楼人数、全部出口容量",
                  input_params=_obj({})),
    func=run.step_perception,
)
```

## 三、提交计划

| 动作 | 目标 | 状态 |
| --- | --- | --- |
| issue（现象 1+2） | openJiuwen 主仓 Issues | 待仓库公开后提交，附最小复现 |
| docs PR（ToolCard name 约束） | openJiuwen 文档目录 | 待仓库公开后提交 |
| 生态资产（工具封装范式 / 三级降级范式） | 本仓 `backend/app/agents/` + `docs/decisions.md` §9 | 已完成，可被他人直接复用 |