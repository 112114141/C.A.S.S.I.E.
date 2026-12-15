# CASSIE-DSM·日志管理

> 记录事件全过程原始轨迹（L0）

## 定位
把每一步轨迹（思考/工具/观察/组件）落库 L0，供审计与回溯。

## 输入
SSE 每步轨迹、事件状态变化。

## 方法
事件运行中逐条追加 raw_logs；writethrough SQLite（WAL）；与事件 id 关联。

## 交付格式
raw_logs 记录集合（可按 event_id 检索）。

## 不确定性与边界
写入失败要记录错误，不静默丢失；不篡改原始观察。

## 运行时映射（CASSIE DEMO）
✅ core/memory.py L0 raw_logs。
