# CASSIE-SMH·唤醒

> 事件触发后唤醒主系统并切换状态

## 定位
事件到来时把系统从待机切到应急，处理完转恢复。

## 输入
事件开始/结束、状态机状态。

## 方法
状态流转 standby → awake → emergency → recovering → standby。

## 交付格式
状态迁移事件。

## 不确定性与边界
状态展示为前端实现（部署形态后续）。

## 运行时映射（CASSIE DEMO）
✅ 前端状态灯 awake/emergency/recovering（状态展示）。
