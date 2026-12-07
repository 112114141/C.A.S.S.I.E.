"""6.4 风险分级规则引擎 + 6.5 置信度（risk_rules.py）。

score = 0.4×severity + 0.3×crowd_density_norm + 0.2×exposed_ratio + 0.1×(1 - nearest_exit_dist_norm)
高风险（任一）：score≥0.75 / (severity=高 且 人员密度>阈值) / 危险源距最近出口<15m
中风险 0.45≤score<0.75；低风险 score<0.45
confidence = 0.5 + 0.3×数据完整度 + 0.2×模型一致性
"""
from __future__ import annotations

from typing import Optional

from .venue import clamp01


def risk_score(severity: float, crowd_density_norm: float, exposed_ratio: float,
               nearest_exit_dist_norm: float) -> float:
    return (0.4 * clamp01(severity)
            + 0.3 * clamp01(crowd_density_norm)
            + 0.2 * clamp01(exposed_ratio)
            + 0.1 * (1.0 - clamp01(nearest_exit_dist_norm)))


def grade_risk(severity: float, crowd_density_norm: float, exposed_ratio: float,
               nearest_exit_dist_norm: float, *, crowd_density: Optional[float] = None,
               crowd_threshold: float = 4.0, nearest_exit_dist_m: Optional[float] = None,
               exit_min_dist_m: float = 15.0, severity_high_threshold: float = 0.75) -> dict:
    score = risk_score(severity, crowd_density_norm, exposed_ratio, nearest_exit_dist_norm)
    triggered = []
    if score >= 0.75:
        triggered.append("score>=0.75")
    if severity >= severity_high_threshold and crowd_density is not None and crowd_density > crowd_threshold:
        triggered.append("severity=high & crowd_density>threshold")
    if nearest_exit_dist_m is not None and nearest_exit_dist_m < exit_min_dist_m:
        triggered.append("hazard_near_exit<15m")
    if triggered:
        level = "high"
    elif score >= 0.45:
        level = "medium"
    else:
        level = "low"
    return {"level": level, "score": round(score, 4), "triggered_rules": triggered}


def data_completeness(map_ok: bool, people_ok: bool, hazard_ok: bool) -> float:
    missing = 3 - sum([bool(map_ok), bool(people_ok), bool(hazard_ok)])
    return max(0.0, 1.0 - 0.33 * missing)


def compute_confidence(data_completeness_value: float, model_consistency: float) -> float:
    c = 0.5 + 0.3 * clamp01(data_completeness_value) + 0.2 * clamp01(model_consistency)
    return max(0.0, min(1.0, c))


def model_consistency(severity: float, crowd_density_norm: float, exposed_ratio: float,
                      nearest_exit_dist_norm: float, **kw) -> float:
    base = grade_risk(severity, crowd_density_norm, exposed_ratio, nearest_exit_dist_norm, **kw)["level"]
    hi = grade_risk(min(1.0, severity * 1.1), crowd_density_norm, exposed_ratio,
                    nearest_exit_dist_norm, **kw)["level"]
    lo = grade_risk(max(0.0, severity * 0.9), crowd_density_norm, exposed_ratio,
                    nearest_exit_dist_norm, **kw)["level"]
    return 1.0 if (base == hi == lo) else 0.5


def evaluate_risk(severity: float, crowd_density_norm: float, exposed_ratio: float,
                  nearest_exit_dist_norm: float, *, map_ok: bool = True, people_ok: bool = True,
                  hazard_ok: bool = True, **kw) -> dict:
    graded = grade_risk(severity, crowd_density_norm, exposed_ratio, nearest_exit_dist_norm, **kw)
    dc = data_completeness(map_ok, people_ok, hazard_ok)
    mc = model_consistency(severity, crowd_density_norm, exposed_ratio, nearest_exit_dist_norm, **kw)
    conf = compute_confidence(dc, mc)
    return {
        **graded,
        "confidence": conf,
        "confidence_pct": round(conf * 100),
        "data_completeness": dc,
        "model_consistency": mc,
    }
