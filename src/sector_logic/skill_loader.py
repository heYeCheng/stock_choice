# -*- coding: utf-8 -*-
"""
SectorLogicSkillLoader: loads skill files from ~/.gstack/skills/sector-logic/.

Independent from existing SkillManager. Specialized for sector logic frameworks,
risk templates, and logic type definitions.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schemas import Framework, RiskTemplate, LogicTypeSkill

logger = logging.getLogger(__name__)


class SectorLogicSkillLoader:
    """
    Loads sector-logic skill files.

    Skill directory structure:
    ~/.gstack/skills/sector-logic/
    ├── logic-types/
    │   ├── 产业趋势.md
    │   └── ...
    ├── frameworks/
    │   ├── 产业趋势-framework.json
    │   └── ...
    └── risk-templates/
        ├── 产业趋势-risk.json
        └── ...
    """

    def __init__(self, skill_dir: str = "~/.gstack/skills/sector-logic"):
        self.skill_dir = Path(skill_dir).expanduser()
        self._cache: Dict[str, Any] = {}

        # Validate directory exists
        if not self.skill_dir.exists():
            logger.warning(f"[SectorLogicSkillLoader] skill directory not found: {self.skill_dir}")
            self.skill_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"[SectorLogicSkillLoader] created skill directory: {self.skill_dir}")

    def load_logic_type(self, category: str) -> Optional[LogicTypeSkill]:
        """
        Load logic type skill (Markdown).

        Args:
            category: Logic type name (e.g., "产业趋势")

        Returns:
            LogicTypeSkill object or None if not found
        """
        cache_key = f"logic_type:{category}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.skill_dir / "logic-types" / f"{category}.md"
        if not path.exists():
            logger.warning(f"[SectorLogicSkillLoader] logic type not found: {category}")
            return None

        content = path.read_text(encoding="utf-8")
        skill = self._parse_logic_type(content, category)

        if skill:
            self._cache[cache_key] = skill

        return skill

    def load_framework(self, category: str) -> Optional[Framework]:
        """
        Load evaluation framework skill (JSON).

        Args:
            category: Logic type name (e.g., "产业趋势")

        Returns:
            Framework object or None if not found/invalid
        """
        cache_key = f"framework:{category}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.skill_dir / "frameworks" / f"{category}-framework.json"
        if not path.exists():
            logger.warning(f"[SectorLogicSkillLoader] framework not found: {category}")
            return None

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            framework = Framework(**data)
            self._cache[cache_key] = framework
            logger.info(f"[SectorLogicSkillLoader] loaded framework: {category}")
            return framework

        except json.JSONDecodeError as e:
            logger.error(f"[SectorLogicSkillLoader] invalid JSON for {category}: {e}")
            return None
        except Exception as e:
            logger.error(f"[SectorLogicSkillLoader] validation error for {category}: {e}")
            return None

    def load_risk_template(self, category: str) -> Optional[RiskTemplate]:
        """
        Load risk template skill (JSON).

        Args:
            category: Logic type name (e.g., "产业趋势")

        Returns:
            RiskTemplate object or None if not found/invalid
        """
        cache_key = f"risk_template:{category}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        path = self.skill_dir / "risk-templates" / f"{category}-risk.json"
        if not path.exists():
            logger.warning(f"[SectorLogicSkillLoader] risk template not found: {category}")
            return None

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            risk_template = RiskTemplate(**data)
            self._cache[cache_key] = risk_template
            logger.info(f"[SectorLogicSkillLoader] loaded risk template: {category}")
            return risk_template

        except json.JSONDecodeError as e:
            logger.error(f"[SectorLogicSkillLoader] invalid JSON for {category}: {e}")
            return None
        except Exception as e:
            logger.error(f"[SectorLogicSkillLoader] validation error for {category}: {e}")
            return None

    def list_logic_types(self) -> List[str]:
        """
        List all available logic types.

        Returns:
            List of logic type names
        """
        logic_types_dir = self.skill_dir / "logic-types"
        if not logic_types_dir.exists():
            return []

        return [f.stem for f in logic_types_dir.glob("*.md")]

    def list_frameworks(self) -> List[str]:
        """
        List all available frameworks.

        Returns:
            List of framework names (without -framework suffix)
        """
        frameworks_dir = self.skill_dir / "frameworks"
        if not frameworks_dir.exists():
            return []

        return [f.stem.replace("-framework", "") for f in frameworks_dir.glob("*.json")]

    def list_risk_templates(self) -> List[str]:
        """
        List all available risk templates.

        Returns:
            List of risk template names (without -risk suffix)
        """
        risk_templates_dir = self.skill_dir / "risk-templates"
        if not risk_templates_dir.exists():
            return []

        return [f.stem.replace("-risk", "") for f in risk_templates_dir.glob("*.json")]

    def clear_cache(self) -> None:
        """Clear the internal cache."""
        self._cache.clear()
        logger.info("[SectorLogicSkillLoader] cache cleared")

    def _parse_logic_type(self, content: str, category: str) -> Optional[LogicTypeSkill]:
        """
        Parse Markdown content into LogicTypeSkill.

        Extracts frontmatter and content sections.
        """
        try:
            lines = content.split("\n")

            # Extract frontmatter
            if not lines[0].strip() == "---":
                logger.error(f"[SectorLogicSkillLoader] missing frontmatter delimiter for {category}")
                return None

            frontmatter_end = 0
            for i, line in enumerate(lines[1:], start=1):
                if line.strip() == "---":
                    frontmatter_end = i
                    break

            if frontmatter_end == 0:
                logger.error(f"[SectorLogicSkillLoader] unclosed frontmatter for {category}")
                return None

            # Parse frontmatter (simple key: value extraction)
            frontmatter = {}
            for line in lines[1:frontmatter_end]:
                if ":" in line:
                    key, value = line.split(":", 1)
                    frontmatter[key.strip()] = value.strip()

            # Extract content sections
            full_content = "\n".join(lines[frontmatter_end + 1:])

            # Extract definition (核心定义 section)
            definition = self._extract_section(full_content, "核心定义")

            # Extract typical scenarios (典型场景 section)
            typical_scenarios = self._extract_list_section(full_content, "典型场景")

            # Extract duration (持续时间 section)
            duration = self._extract_section(full_content, "持续时间")

            # Extract rules (判定规则 section)
            rules = self._extract_list_section(full_content, "判定规则")

            return LogicTypeSkill(
                name=frontmatter.get("name", category),
                category="logic-type",
                version=frontmatter.get("version", "1.0"),
                definition=definition,
                typical_scenarios=typical_scenarios,
                duration=duration,
                rules=rules,
            )

        except Exception as e:
            logger.error(f"[SectorLogicSkillLoader] parse error for {category}: {e}")
            return None

    def _extract_section(self, content: str, section_name: str) -> Optional[str]:
        """Extract a section's content from Markdown."""
        lines = content.split("\n")
        in_section = False
        section_lines = []

        for line in lines:
            if line.startswith(f"## {section_name}"):
                in_section = True
                continue
            elif line.startswith("## "):
                if in_section:
                    break
            elif in_section:
                section_lines.append(line)

        return "\n".join(section_lines).strip() if section_lines else None

    def _extract_list_section(self, content: str, section_name: str) -> Optional[List[str]]:
        """Extract a list section from Markdown."""
        section_content = self._extract_section(content, section_name)
        if not section_content:
            return None

        items = []
        for line in section_content.split("\n"):
            line = line.strip()
            if line.startswith("- "):
                items.append(line[2:])
            elif line[0].isdigit() and ". " in line:
                # Handle numbered lists like "1. 必须有需求侧..."
                items.append(line.split(". ", 1)[1])

        return items if items else None
