# CASSIE-DSM·自演进

> 演习后对比多轮利用率，演进参数并复跑校验，无改善即回滚

## 定位
针对拥堵问题做参数级自演进，并保证变更有效。

## 输入
多轮人流（×1.0/×1.25/×1.5）的利用率与拥堵出口。

## 方法
超预警线（warn 0.85 / red 0.9）演进：拥堵出口容量系数 ×1.05 + 其他出口权重 +1；第 4 遍复跑对比，无改善回滚（kept=false）。

## 交付格式
{rounds[], evolution_log[], before/after max_utilization, kept, reason}。

## 不确定性与边界
如实标注：参数级自演进（简化），非 Skills 级自演进；不宣称“调了就更好”。

## 运行时映射（CASSIE DEMO）
🟡 core/drills.py + POST /api/drills（参数级简化实现）。
