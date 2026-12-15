# CASSIE-DSM·历史学习

> 维护场所画像（L3）并提供历史参照

## 定位
沉淀该场所历史最大人流、最大利用率、平均时长、拥堵出口，供下次决策参照。

## 输入
已完成的 L1/L2 记录。

## 方法
聚合 venue_profiles；/api/history 返回；决策解释引用上次利用率。

## 交付格式
venue_profiles 画像 + 历史参照文本（如“上次最大利用率 0.93”）。

## 不确定性与边界
无历史时返回空并明说“暂无历史参照”，不编造。

## 运行时映射（CASSIE DEMO）
✅ core/memory.py L3 venue_profiles + /api/history。
