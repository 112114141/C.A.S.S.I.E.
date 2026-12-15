# CASSIE 应急疏散决策台

WorkSwarm / JiuwenSwarm 应用插件（application plugin）。

## 功能

- 侧栏入口「CASSIE 应急疏散决策台」，iframe 设置页
- WS 方法：`cassie.demo.panel.settings.get` / `cassie.demo.panel.settings.update`
- 配置持久化：`~/.jiuwenswarm/cassie-demo-panel.json`

## 安装

1. 把本目录整体拷到 `~/.jiuwenswarm/application_plugins/cassie-demo-panel/`
2. 完全退出并重启 WorkSwarm

## 卸载

1. 删 `~/.jiuwenswarm/application_plugins/cassie-demo-panel/`
2. 删 `~/.jiuwenswarm/cassie-demo-panel.json`
3. 重启 WorkSwarm

## 结构

```
extension.yaml          # 插件清单
extension.py            # 后端：钩子 + WS 方法 + 配置读写
frontend/dist/index.html # 设置页（WS 客户端 + 主题同步自带）
```
