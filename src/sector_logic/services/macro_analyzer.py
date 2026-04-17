# -*- coding: utf-8 -*-
"""
MacroAnalyzer: analyzes macro environment and produces macro_thesis_score.

Input:
  - Macro data snapshot (China + US + Global)
  - Polymarket prediction data
  - Skill files: macro/evaluation-framework.json, macro/state-classification.json

Process:
  1. Load macro evaluation framework from skill file
  2. Evaluate each dimension (China/US/Global) using LLM or rules
  3. Compute weighted macro_thesis_score (0-1)
  4. Classify macro_state (loose/neutral/tight)

Output:
  - macro_thesis_score: 0-1 (higher = more favorable for stocks)
  - macro_state: "loose" | "neutral" | "tight"
  - summary: Human-readable summary
  - dimension_scores: Dict[dimension, score]
"""

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class MacroAnalyzer:
    """
    Analyzes macro environment and produces macro_thesis_score.

    Supports:
    - LLM-based evaluation (preferred)
    - Rule-based fallback (when LLM unavailable)
    """

    def __init__(self, skill_loader, llm_client=None, datastore=None):
        self.skill_loader = skill_loader
        self.llm_client = llm_client
        self.datastore = datastore
        self._framework = None
        self._state_config = None

    def _load_framework(self) -> Dict[str, Any]:
        """Load macro evaluation framework from skill file."""
        if self._framework:
            return self._framework

        # Try loading via skill_loader method if available
        try:
            framework = self.skill_loader._load_json_model(
                "macro/evaluation-framework.json",
                type("MockModel", (), {"__init__": lambda self, **kwargs: setattr(self, "__dict__", kwargs)})
            )
            if framework:
                self._framework = framework.__dict__
                return self._framework
        except Exception:
            pass

        # Fallback: load directly from file
        skill_dir = self.skill_loader.skill_dir
        framework_path = skill_dir / "macro" / "evaluation-framework.json"
        if framework_path.exists():
            self._framework = json.loads(framework_path.read_text(encoding="utf-8"))
        else:
            self._framework = {"dimensions": []}

        return self._framework

    def _load_state_config(self) -> Dict[str, Any]:
        """Load macro state classification config from skill file."""
        if self._state_config:
            return self._state_config

        try:
            config = self.skill_loader._load_json_model(
                "macro/state-classification.json",
                type("MockModel", (), {"__init__": lambda self, **kwargs: setattr(self, "__dict__", kwargs)})
            )
            if config:
                self._state_config = config.__dict__
                return self._state_config
        except Exception:
            pass

        # Fallback: load directly from file
        skill_dir = self.skill_loader.skill_dir
        config_path = skill_dir / "macro" / "state-classification.json"
        if config_path.exists():
            self._state_config = json.loads(config_path.read_text(encoding="utf-8"))
        else:
            self._state_config = {"state_classification": {}}

        return self._state_config

    async def analyze(self, macro_data: Dict[str, Any], polymarket_data: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Run macro analysis.

        Args:
            macro_data: Macro snapshot from MacroCollector
            polymarket_data: Polymarket data (optional, merged into macro_data)

        Returns:
            Dict with macro_thesis_score, macro_state, summary, dimension_scores
        """
        logger.info("[MacroAnalyzer] starting macro analysis")

        # Merge Polymarket data
        if polymarket_data:
            macro_data["global"]["polymarket"] = polymarket_data

        # Load skill configs
        framework = self._load_framework()
        state_config = self._load_state_config()

        # Evaluate each dimension
        dimension_scores = await self._evaluate_dimensions(macro_data, framework)

        # Compute weighted score
        macro_thesis_score = self._compute_weighted_score(dimension_scores, framework)

        # Classify macro state
        macro_state = self._classify_state(macro_thesis_score, state_config)

        # Generate summary
        summary = self._generate_summary(macro_thesis_score, macro_state, dimension_scores)

        result = {
            "macro_thesis_score": round(macro_thesis_score, 4),
            "macro_state": macro_state,
            "summary": summary,
            "dimension_scores": dimension_scores,
            "snapshot_date": macro_data.get("snapshot_date", date.today().isoformat()),
        }

        logger.info(f"[MacroAnalyzer] macro_thesis_score={macro_thesis_score:.2f}, state={macro_state}")
        return result

    async def _evaluate_dimensions(self, macro_data: Dict, framework: Dict) -> Dict[str, float]:
        """Evaluate each macro dimension."""
        dimensions = framework.get("dimensions", [])
        scores = {}

        for dim in dimensions:
            dim_name = dim.get("name", "")
            data_source = dim.get("data_source", "")

            if "中国" in dim_name or "China" in dim_name:
                scores["china"] = self._evaluate_china_dimension(macro_data.get("china", {}), macro_data.get("china_score", 5))
            elif "美国" in dim_name or "US" in dim_name or "America" in dim_name:
                scores["us"] = self._evaluate_us_dimension(macro_data.get("us", {}), macro_data.get("us_score", 5))
            elif "全球" in dim_name or "Global" in dim_name:
                scores["global"] = self._evaluate_global_dimension(macro_data.get("global", {}), macro_data.get("global_score", 5))
            else:
                scores[dim_name.lower()] = 5.0  # default neutral score

        return scores

    def _evaluate_china_dimension(self, china_data: Dict, base_score: float) -> float:
        """Evaluate China macro dimension."""
        score = base_score

        # SHIBOR overnight rate (liquidity)
        shibor = china_data.get("shibor_overnight")
        if shibor:
            if shibor < 1.8:
                score += 1.5  # 宽松
            elif shibor > 2.5:
                score -= 1.0  # 偏紧

        # CPI/PPI (inflation)
        cpi = china_data.get("cpi")
        ppi = china_data.get("ppi")
        if cpi and ppi:
            if 1 < cpi < 3 and -2 < ppi < 2:
                score += 0.5  # 温和通胀
            elif cpi > 4 or ppi > 5:
                score -= 1.0  # 高通胀
            elif cpi < 0 or ppi < -3:
                score -= 0.5  # 通缩风险

        # Market performance
        market_chg = china_data.get("market_pct_chg")
        if market_chg is not None:
            if market_chg > 2:
                score += 1.0
            elif market_chg > 0:
                score += 0.5
            elif market_chg < -2:
                score -= 0.5

        return max(0, min(10, score))

    def _evaluate_us_dimension(self, us_data: Dict, base_score: float) -> float:
        """Evaluate US macro dimension."""
        score = base_score

        # Treasury 10Y yield
        treasury_10y = us_data.get("treasury_10y")
        if treasury_10y:
            if treasury_10y < 3.5:
                score += 1.5  # 低利率利好
            elif treasury_10y > 5.0:
                score -= 1.5  # 高利率利空
            elif treasury_10y > 4.5:
                score -= 0.5

        # Fed funds rate (if available)
        fed_rate = us_data.get("fed_funds_rate")
        if fed_rate:
            if fed_rate > 5.5:
                score -= 1.0  # 高利率
            elif fed_rate < 3.0:
                score += 1.0

        return max(0, min(10, score))

    def _evaluate_global_dimension(self, global_data: Dict, base_score: float) -> float:
        """Evaluate global macro dimension."""
        score = base_score

        # Geopolitical risk
        geo_risk = global_data.get("geopolitical_risk", "normal")
        if geo_risk == "elevated":
            score -= 1.5
        elif geo_risk == "severe":
            score -= 3.0

        # Tariff risk
        tariff_risk = global_data.get("tariff_risk", "normal")
        if tariff_risk == "elevated":
            score -= 1.0
        elif tariff_risk == "severe":
            score -= 2.0

        # Polymarket probability (if available)
        polymarket = global_data.get("polymarket", {})
        if polymarket:
            # Average probability across markets (lower probability of bad events = better)
            avg_prob = sum(m.get("probability", 0.5) for m in polymarket.values() if m) / len(polymarket)
            if avg_prob < 0.3:
                score += 1.0  # 低概率坏事件
            elif avg_prob > 0.6:
                score -= 1.0  # 高概率坏事件

        return max(0, min(10, score))

    def _compute_weighted_score(self, dimension_scores: Dict[str, float], framework: Dict) -> float:
        """Compute weighted macro_thesis_score (0-1)."""
        dimensions = framework.get("dimensions", [])

        total_score = 0.0
        total_weight = 0.0

        for dim in dimensions:
            dim_name = dim.get("name", "").lower()
            weight = dim.get("weight", 1.0)

            # Map dimension name to score key
            if "中国" in dim_name or "china" in dim_name:
                score = dimension_scores.get("china", 5.0)
            elif "美国" in dim_name or "us" in dim_name or "america" in dim_name:
                score = dimension_scores.get("us", 5.0)
            elif "全球" in dim_name or "global" in dim_name:
                score = dimension_scores.get("global", 5.0)
            else:
                score = 5.0

            total_score += score * weight
            total_weight += weight

        if total_weight == 0:
            return 0.5

        # Normalize to 0-1 (dimension scores are 0-10)
        return (total_score / total_weight) / 10.0

    def _classify_state(self, macro_thesis_score: float, state_config: Dict) -> str:
        """Classify macro_state based on score."""
        state_class = state_config.get("state_classification", {})

        # Check loose threshold
        loose = state_class.get("loose", {})
        if macro_thesis_score >= loose.get("min_score", 0.7):
            return "loose"

        # Check tight threshold
        tight = state_class.get("tight", {})
        if macro_thesis_score <= tight.get("max_score", 0.4):
            return "tight"

        # Default: neutral
        return "neutral"

    def _generate_summary(self, macro_thesis_score: float, macro_state: str, dimension_scores: Dict[str, float]) -> str:
        """Generate human-readable summary."""
        china_score = dimension_scores.get("china", 5.0)
        us_score = dimension_scores.get("us", 5.0)
        global_score = dimension_scores.get("global", 5.0)

        china_state = "宽松" if china_score >= 7 else "中性" if china_score >= 5 else "偏紧"
        us_state = "有利" if us_score >= 7 else "中性" if us_score >= 5 else "不利"
        global_state = "稳定" if global_score >= 7 else "风险" if global_score < 5 else "中性"

        macro_state_cn = "宽松" if macro_state == "loose" else "紧缩" if macro_state == "tight" else "中性"

        summary = (
            f"宏观环境：{macro_state_cn}（得分：{macro_thesis_score:.2f}）| "
            f"中国：{china_state}（{china_score:.1f}）| "
            f"美国：{us_state}（{us_score:.1f}）| "
            f"全球：{global_state}（{global_score:.1f}）"
        )

        return summary

    async def needs_update(self, d: date, last_update_date: Optional[date], event_triggered: bool) -> bool:
        """
        Check if macro analysis needs to be re-run.

        Args:
            d: Current analysis date
            last_update_date: Last macro analysis date
            event_triggered: Whether an event trigger was detected

        Returns:
            True if re-run needed, False otherwise
        """
        # Event trigger always forces re-run
        if event_triggered:
            logger.info("[MacroAnalyzer] event trigger detected, forcing re-run")
            return True

        # No previous analysis, need to run
        if not last_update_date:
            return True

        # Check days since last update (weekly update by default)
        days_since_update = (d - last_update_date).days
        if days_since_update >= 7:
            logger.info(f"[MacroAnalyzer] {days_since_update} days since last update, running weekly update")
            return True

        logger.info(f"[MacroAnalyzer] skipping update ({days_since_update} days since last)")
        return False
