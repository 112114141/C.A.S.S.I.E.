# 向 openJiuwen 生态上游提交 issue / PR（实战流程）

适用：把在 JiuwenSwarm / agent-core / agent-gateway 上踩到的 bug 反馈并修复给上游。

## 0. 前置
- 确认目标仓（GitHub 组织是 `openJiuwen-ai`，非 `openJiuwen`）：`agent-core`、`agent-gateway`、`jiuwenswarm`。
- 已签 openJiuwen CLA（GitHub `license/cla` 检查会变绿）；贡献按 Apache-2.0 许可。
- 用 `gh auth status` 确认登录账号与 commit 邮箱一致（CLA 绑定 GitHub 账号）。

## 1. 先写高质量 issue（可复现）
- 环境/版本、症状、日志原文（只取英文关键行）、代码位置（`文件:行号`）、触发条件、期望、workaround。
- 代码位置用 git 源码核对（`gh api repos/<repo>/contents/<path>?ref=develop | base64 -d`），不要凭记忆。

## 2. 本地改 + 自检
- 改完 `python -m py_compile <file>`；保持**最小 diff**。
- **换行用 LF**：Windows 上 `Path.read_text()` 会把 CRLF 归一化，`write_text()` 又写回 CRLF，导致整文件 diff。改为
  `data = p.read_bytes(); text = data.decode('utf-8'); ...; p.write_bytes(text.encode('utf-8'))`。

## 3. fork → 分支 → 提交 → PR（纯 GitHub API，免 clone 大仓）
```bash
gh repo fork <org>/<repo> --clone=false
SHA=$(gh api repos/<you>/<repo>/git/ref/heads/develop --jq .object.sha)
gh api -X POST repos/<you>/<repo>/git/refs -f ref=refs/heads/<branch> -f sha=$SHA
FILE_SHA=$(gh api "repos/<you>/<repo>/contents/<path>?ref=<branch>" --jq .sha)
# 大文件不要用 -f content=<base64>（Windows 命令行 32K 上限会 WinError 206）
# 改为把请求体写文件，用 --input：
python -c "import base64,json;open('payload.json','w').write(json.dumps({'message':MSG,'content':base64.b64encode(open(F,'rb').read()).decode(),'branch':BR,'sha':FSHA}))"
gh api -X PUT repos/<you>/<repo>/contents/<path> --input payload.json
gh pr create -R <org>/<repo> --head <you>:<branch> --base develop --title "<title>" --body-file body.md
```

## 4. 规范与合规（易忽略）
- **Conventional Commits** + **sign-off**：`git commit -s -m "fix(scope): ..."`；CONTRIBUTING 常要求 `Signed-off-by`。
  用 API 建 commit 时 message 别拼成 "fix: fix(...)" 双前缀；如需补 sign-off，clone fork 后 `reset --soft` 重提交再 `push -f`。
- 新文件需带与仓库一致的**版权/许可证头**；只改现有文件则沿用原头。
- 不提交任何密钥/内部数据/第三方代码；引用他人代码需确认许可。
- 提交后看 `gh pr view <n> --json statusCheckRollup`：`license/cla` 应为 SUCCESS。

## 5. 回写自有提交物
- 把 issue/PR 真实链接写进作品 `ecosystem/ecosystem_report.md §2.2`（评分需要"真实发布/链接"）。
- 自有仓补 **LICENSE(Apache-2.0) / NOTICE / THIRD_PARTY**，分发包/清单声明许可，避免"无许可证"合规缺口。
