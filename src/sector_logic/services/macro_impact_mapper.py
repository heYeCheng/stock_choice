# -*- coding: utf-8 -*-
"""
MacroImpactMapper: maps macro analysis results to sector-level adjustments.

Input:
  - Macro analysis result (macro_thesis_score, macro_state)
  - Sector sensitivity config (from macro/sector-sensitivity-config.json)

Process:
  1. Load sector sensitivity configuration from skill file
  2. For each sector, compute sector_macro_adjustment based on:
     - macro_thesis_score deviation from neutral (0.5)
     - Sector's sensitivity to China/US/Global
  3. Return Dict[sector, adjustment_score]

Output:
  - sector_adjustments: Dict[sector, adjustment_score]
    - adjustment_score range: -0.15 to +0.15
    - Positive = favorable for sector
    - Negative = unfavorable for sector

Formula:
  sector_macro_adjustment = (macro_thesis_score - 0.5) × sector_sensitivity × 0.3
"""

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class MacroImpactMapper:
    """
    Maps macro analysis results to sector-level adjustments.
    """

    def __init__(self, skill_loader):
        self.skill_loader = skill_loader
        self._config = None

    def _load_config(self) -> Dict[str, Any]:
        """Load sector sensitivity config from skill file."""
        if self._config:
            return self._config

        # Try loading via skill_loader method if available
        try:
            config = self.skill_loader._load_json_model(
                "macro/sector-sensitivity-config.json",
                type("MockModel", (), {"__init__": lambda self, **kwargs: setattr(self, "__dict__", kwargs)})
            )
            if config:
                self._config = config.__dict__
                return self._config
        except Exception:
            pass

        # Fallback: load directly from file
        skill_dir = self.skill_loader.skill_dir
        config_path = skill_dir / "macro" / "sector-sensitivity-config.json"
        if config_path.exists():
            self._config = json.loads(config_path.read_text(encoding="utf-8"))
        else:
            self._config = {"sectors": []}

        return self._config

    def compute(self, macro_result: Dict[str, Any], sector_list: Optional[List[str]] = None) -> Dict[str, float]:
        """
        Compute sector-level macro adjustments.

        Args:
            macro_result: Result from MacroAnalyzer.analyze()
            sector_list: Optional list of sectors to compute (uses config sectors if None)

        Returns:
            Dict[sector, adjustment_score] where adjustment_score is -0.15 to +0.15
        """
        logger.info("[MacroImpactMapper] computing sector adjustments")

        config = self._load_config()
        sectors_config = config.get("sectors", [])

        macro_thesis_score = macro_result.get("macro_thesis_score", 0.5)
        macro_state = macro_result.get("macro_state", "neutral")

        # Build sensitivity lookup
        sensitivity_map = {}
        for sector_cfg in sectors_config:
            sector_name = sector_cfg.get("sector", "")
            sensitivity = sector_cfg.get("sensitivity", {})
            sensitivity_map[sector_name] = sensitivity

        # Compute adjustments
        adjustments = {}

        # If sector_list provided, use it; otherwise use all sectors from config
        sectors_to_compute = sector_list if sector_list else list(sensitivity_map.keys())

        for sector in sectors_to_compute:
            sensitivity = sensitivity_map.get(sector, {"china": 0.5, "us": 0.3, "global": 0.2})

            # Compute weighted sensitivity (default equal weights)
            china_sens = sensitivity.get("china", 0.5)
            us_sens = sensitivity.get("us", 0.3)
            global_sens = sensitivity.get("global", 0.2)

            # Normalize sensitivity to 0-1 range
            avg_sensitivity = (china_sens + us_sens + global_sens) / 3.0

            # Compute adjustment: (macro_thesis_score - 0.5) × sensitivity × 0.3
            # Range: -0.15 to +0.15
            adjustment = (macro_thesis_score - 0.5) * avg_sensitivity * 0.3
            adjustment = round(adjustment, 4)

            adjustments[sector] = adjustment

        # Log summary
        positive_sectors = [s for s, adj in adjustments.items() if adj > 0.02]
        negative_sectors = [s for s, adj in adjustments.items() if adj < -0.02]

        logger.info(
            f"[MacroImpactMapper] computed {len(adjustments)} sectors: "
            f"{len(positive_sectors)} positive, {len(negative_sectors)} negative"
        )

        if positive_sectors:
            logger.debug(f"[MacroImpactMapper] positive sectors: {positive_sectors}")
        if negative_sectors:
            logger.debug(f"[MacroImpactMapper] negative sectors: {negative_sectors}")

        return adjustments

    def get_sector_sensitivity(self, sector: str) -> Dict[str, float]:
        """
        Get sensitivity config for a specific sector.

        Args:
            sector: Sector name

        Returns:
            Dict with china/us/global sensitivity values
        """
        config = self._load_config()
        sectors_config = config.get("sectors", [])

        for sector_cfg in sectors_config:
            if sector_cfg.get("sector") == sector:
                return sector_cfg.get("sensitivity", {"china": 0.5, "us": 0.3, "global": 0.2})

        # Default sensitivity for unknown sectors
        return {"china": 0.5, "us": 0.3, "global": 0.2}

    def get_most_sensitive_sectors(self, macro_dimension: str, top_n: int = 5) -> List[Dict[str, Any]]:
        """
        Get sectors most sensitive to a specific macro dimension.

        Args:
            macro_dimension: "china", "us", or "global"
            top_n: Number of sectors to return

        Returns:
            List of {sector, sensitivity, description} dicts, sorted by sensitivity descending
        """
        config = self._load_config()
        sectors_config = config.get("sectors", [])

        sensitive_sectors = []
        for sector_cfg in sectors_config:
            sector = sector_cfg.get("sector", "")
            sensitivity = sector_cfg.get("sensitivity", {})
            dim_sensitivity = sensitivity.get(macro_dimension, 0.0)

            sensitive_sectors.append({
                "sector": sector,
                "sensitivity": dim_sensitivity,
                "description": sector_cfg.get("description", ""),
            })

        # Sort by sensitivity descending
        sensitive_sectors.sort(key=lambda x: x["sensitivity"], reverse=True)

        return sensitive_sectors[:top_n]
