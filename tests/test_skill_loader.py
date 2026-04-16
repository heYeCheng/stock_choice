# -*- coding: utf-8 -*-
"""
Tests for SectorLogicSkillLoader.
"""

import pytest
from pathlib import Path

from src.sector_logic.skill_loader import SectorLogicSkillLoader
from src.sector_logic.schemas import Framework, RiskTemplate


class TestSectorLogicSkillLoader:
    """Test cases for SectorLogicSkillLoader."""

    @pytest.fixture
    def loader(self):
        """Create a loader instance."""
        return SectorLogicSkillLoader()

    def test_list_logic_types(self, loader):
        """Test listing all logic types."""
        logic_types = loader.list_logic_types()
        assert len(logic_types) == 10
        assert "产业趋势" in logic_types
        assert "政策驱动" in logic_types
        assert "供需周期" in logic_types
        assert "流动性" in logic_types
        assert "事件驱动" in logic_types
        assert "估值重构" in logic_types
        assert "成本反转" in logic_types
        assert "技术革命" in logic_types
        assert "竞争格局变化" in logic_types
        assert "制度变革" in logic_types

    def test_list_frameworks(self, loader):
        """Test listing all frameworks."""
        frameworks = loader.list_frameworks()
        assert len(frameworks) == 10
        assert "产业趋势" in frameworks

    def test_list_risk_templates(self, loader):
        """Test listing all risk templates."""
        risk_templates = loader.list_risk_templates()
        assert len(risk_templates) == 10
        assert "产业趋势" in risk_templates

    def test_load_framework_industry_trend(self, loader):
        """Test loading 产业趋势 framework."""
        framework = loader.load_framework("产业趋势")
        assert framework is not None
        assert framework.logic_type == "产业趋势"
        assert framework.version == 1
        assert len(framework.dimensions) == 5
        assert abs(sum(d.weight for d in framework.dimensions) - 1.0) < 0.01

        # Check first dimension
        dim = framework.dimensions[0]
        assert dim.name == "需求验证"
        assert dim.weight == 0.3
        assert "下游订单" in dim.data_source
        assert dim.scoring_prompt is not None

    def test_load_framework_policy_driven(self, loader):
        """Test loading 政策驱动 framework."""
        framework = loader.load_framework("政策驱动")
        assert framework is not None
        assert framework.logic_type == "政策驱动"
        assert len(framework.dimensions) == 5

        dim = framework.dimensions[0]
        assert dim.name == "政策明确性"
        assert dim.weight == 0.3

    def test_load_framework_supply_demand(self, loader):
        """Test loading 供需周期 framework."""
        framework = loader.load_framework("供需周期")
        assert framework is not None
        assert framework.logic_type == "供需周期"
        assert len(framework.dimensions) == 5

        dim = framework.dimensions[0]
        assert dim.name == "供给端"
        assert dim.weight == 0.25

    def test_load_risk_template_industry_trend(self, loader):
        """Test loading 产业趋势 risk template."""
        risk_template = loader.load_risk_template("产业趋势")
        assert risk_template is not None
        assert risk_template.logic_type == "产业趋势"
        assert len(risk_template.risk_factors) == 5

        risk = risk_template.risk_factors[0]
        assert risk.risk == "需求不及预期"
        assert "云厂商资本开支" in risk.source
        assert risk.trigger_prompt is not None
        assert risk.suggestion in ["观察", "减仓", "离场"]

    def test_load_risk_template_policy_driven(self, loader):
        """Test loading 政策驱动 risk template."""
        risk_template = loader.load_risk_template("政策驱动")
        assert risk_template is not None
        assert risk_template.logic_type == "政策驱动"
        assert len(risk_template.risk_factors) == 5

        risk = risk_template.risk_factors[0]
        assert risk.risk == "政策方向反转"

    def test_load_logic_type_industry_trend(self, loader):
        """Test loading 产业趋势 logic type."""
        logic_type = loader.load_logic_type("产业趋势")
        assert logic_type is not None
        assert logic_type.name == "产业趋势"
        assert logic_type.category == "logic-type"
        assert logic_type.definition is not None
        assert "需求" in logic_type.definition or "供给" in logic_type.definition
        assert logic_type.typical_scenarios is not None
        assert len(logic_type.typical_scenarios) > 0
        assert logic_type.duration is not None
        assert logic_type.rules is not None
        assert len(logic_type.rules) == 4

    def test_load_logic_type_policy_driven(self, loader):
        """Test loading 政策驱动 logic type."""
        logic_type = loader.load_logic_type("政策驱动")
        assert logic_type is not None
        assert logic_type.name == "政策驱动"
        assert "政策" in logic_type.definition

    def test_load_nonexistent_framework(self, loader):
        """Test loading a nonexistent framework."""
        framework = loader.load_framework("非逻辑类型")
        assert framework is None

    def test_load_nonexistent_risk_template(self, loader):
        """Test loading a nonexistent risk template."""
        risk_template = loader.load_risk_template("非逻辑类型")
        assert risk_template is None

    def test_load_nonexistent_logic_type(self, loader):
        """Test loading a nonexistent logic type."""
        logic_type = loader.load_logic_type("非逻辑类型")
        assert logic_type is None

    def test_cache_loading(self, loader):
        """Test that caching works correctly."""
        # First load
        framework1 = loader.load_framework("产业趋势")
        # Second load (should be cached)
        framework2 = loader.load_framework("产业趋势")
        assert framework1 is framework2

    def test_clear_cache(self, loader):
        """Test clearing the cache."""
        loader.load_framework("产业趋势")
        loader.clear_cache()
        # After clearing, should reload from disk
        framework = loader.load_framework("产业趋势")
        assert framework is not None

    def test_framework_weights_validation(self, loader):
        """Test that framework weights sum to 1.0."""
        for category in loader.list_frameworks():
            framework = loader.load_framework(category)
            assert framework is not None, f"Failed to load framework: {category}"
            total_weight = sum(d.weight for d in framework.dimensions)
            assert 0.95 <= total_weight <= 1.05, f"Weights for {category} sum to {total_weight}"

    def test_framework_dimension_count(self, loader):
        """Test that all frameworks have exactly 5 dimensions."""
        for category in loader.list_frameworks():
            framework = loader.load_framework(category)
            assert framework is not None
            assert len(framework.dimensions) == 5, f"{category} has {len(framework.dimensions)} dimensions"

    def test_risk_template_factors(self, loader):
        """Test that all risk templates have risk factors."""
        for category in loader.list_risk_templates():
            risk_template = loader.load_risk_template(category)
            assert risk_template is not None
            assert len(risk_template.risk_factors) > 0

    def test_risk_template_suggestion_values(self, loader):
        """Test that all risk factors have valid suggestion values."""
        valid_suggestions = {"观察", "减仓", "离场"}
        for category in loader.list_risk_templates():
            risk_template = loader.load_risk_template(category)
            assert risk_template is not None
            for risk in risk_template.risk_factors:
                assert risk.suggestion in valid_suggestions, f"Invalid suggestion for {category}/{risk.risk}: {risk.suggestion}"
