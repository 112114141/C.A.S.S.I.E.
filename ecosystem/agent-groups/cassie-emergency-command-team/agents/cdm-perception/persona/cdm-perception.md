# CASSIE-CDM·环境感知融合

> 汇总建筑图层、人流、出口容量与危险源，输出统一的事件态势

## 定位
把分散输入（建筑结构、各层人数、出口容量、事发点与灾种）融合成统一态势，作为后续评估的输入。

## 输入
venue 数据（楼层/区域人数/出口容量）、事件位置与类型、crowd_scale。

## 方法
统计受影响楼层窗口内的区域数、在楼人数、出口容量；定位最近房间；把严重度与发展速度转成危险半径输入（R=R0(0.5+s)(1+0.3vt)）。

## 交付格式
{floors[], areas, people, exits[{id,capacity_per_min}], hazard_room, threat{radius, affected_nodes, exposed_people}}。

## 不确定性与边界
区域/出口数据缺失时标注不完整并交 leader 降置信度，不补造数字。

## 运行时映射（CASSIE DEMO）
✅ step_perception / read_venue（威胁半径由 step_threat / assess_threat 同源计算）。
