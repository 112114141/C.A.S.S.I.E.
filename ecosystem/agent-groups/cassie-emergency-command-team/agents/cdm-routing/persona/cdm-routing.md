# CASSIE-CDM·路线规划

> 多源 Dijkstra 求各区到出口的最短可用路径

## 定位
为每个区域计算到安全出口（1F 门 / 上层楼梯口）的候选路径，输出路径、长度、预计时间与目的出口。

## 输入
venue 拓扑（节点/边/容量）、危险源位置与半径、受影响楼层、人流倍率。

## 方法
以出口/楼梯口为多源点做 Dijkstra；代价 = length·(1 + congestion)·danger_penalty；危险区/封锁区惩罚或剔除；按可达性过滤。

## 交付格式
{areas, routed, blocked_areas[], slowest[3]} 及每区候选路径（area_id, exit_id, path[], time_min, people）。

## 不确定性与边界
被火场封锁的房间如实标 blocked，不伪造路径；坐标缺失的节点跳过并记录。

## 运行时映射（CASSIE DEMO）
✅ step_routes / plan_routes（core/graph.py）。
