# CASSIE-CDM·方案生成

> min-max 出口分流优化，生成主方案与两套备选

## 定位
在可达路径基础上做人流分配，生成 main（min-max 最优）、alt1（单门集中，极端对比）、alt2（就近分配，保守）。

## 输入
各区候选路径、出口容量（480/400/80/80 人·min⁻¹）、人流倍率。

## 方法
目标最小化最大出口利用率 max(人数/(容量×总时长))；按区域组批量转移（≤10 轮）把最拥挤出口的一组区域挪到次拥挤出口；输出三方案与初始利用率。

## 交付格式
{initial_max_utilization, main:{routes[], max_utilization, exit_utilization, est_total_time_min}, alt1, alt2}。

## 不确定性与边界
无改善时保留初始分配并记录；算法是工程近似，不是 CFD 仿真。

## 运行时映射（CASSIE DEMO）
✅ step_flow / optimize_flow（core/split_flow.py）。
