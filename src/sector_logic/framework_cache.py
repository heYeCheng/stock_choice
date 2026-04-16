# -*- coding: utf-8 -*-
"""
FrameworkCache: caches evaluation frameworks by logic type.

同类型板块共享同一套框架模板，大幅降低 LLM 调用成本。

Re-generate framework only when:
  1. New logic type discovered (not in predefined catalog)
  2. Existing framework fails to explain sector price behavior for 5 consecutive days
  3. User manually triggers re-generation
"""

import json
import logging
from datetime import date
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


# Predefined framework templates for each logic category
DEFAULT_FRAMEWORKS = {
    "产业趋势": {
        "logic_type": "产业趋势",
        "dimensions": [
            {"name": "需求验证", "weight": 0.3, "data_source": "下游订单、销量数据、云厂商资本开支"},
            {"name": "供给验证", "weight": 0.2, "data_source": "产能扩张计划、交付周期"},
            {"name": "竞争格局", "weight": 0.2, "data_source": "市占率变化、新进入者威胁"},
            {"name": "技术路线稳定性", "weight": 0.15, "data_source": "学术论文、专利、竞品发布"},
            {"name": "产业链完整性", "weight": 0.15, "data_source": "供应链数据、海关数据"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "政策驱动": {
        "logic_type": "政策驱动",
        "dimensions": [
            {"name": "政策明确性", "weight": 0.3, "data_source": "政府文件、部委表态"},
            {"name": "执行确认", "weight": 0.2, "data_source": "地方配套政策、资金到位"},
            {"name": "资金规模", "weight": 0.2, "data_source": "财政预算、补贴规模"},
            {"name": "政策持续性", "weight": 0.15, "data_source": "政策文件有效期、历史类似政策"},
            {"name": "国际环境", "weight": 0.15, "data_source": "制裁、关税、出口管制"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "供需周期": {
        "logic_type": "供需周期",
        "dimensions": [
            {"name": "供给端", "weight": 0.25, "data_source": "能繁母猪存栏量、产能利用率、库存数据"},
            {"name": "需求端", "weight": 0.25, "data_source": "消费量趋势、季节性因素、替代品价格"},
            {"name": "价格周期", "weight": 0.2, "data_source": "价格位置、成本-利润周期"},
            {"name": "周期相位", "weight": 0.15, "data_source": "历史周期对比、领先指标"},
            {"name": "外部冲击", "weight": 0.15, "data_source": "疫情、战争、自然灾害"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "流动性": {
        "logic_type": "流动性",
        "dimensions": [
            {"name": "货币政策", "weight": 0.3, "data_source": "MLF/SLF/逆回购操作、DR007"},
            {"name": "资金流向", "weight": 0.25, "data_source": "北向资金、融资融券、M2"},
            {"name": "信用环境", "weight": 0.2, "data_source": "社融数据、信用利差、违约事件"},
            {"name": "汇率", "weight": 0.15, "data_source": "汇率数据、外汇储备"},
            {"name": "跨市场比较", "weight": 0.1, "data_source": "股债性价比、海外利率"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "事件驱动": {
        "logic_type": "事件驱动",
        "dimensions": [
            {"name": "事件强度", "weight": 0.3, "data_source": "新闻热度、社交媒体讨论"},
            {"name": "影响范围", "weight": 0.25, "data_source": "受影响公司数量、行业覆盖"},
            {"name": "持续时间", "weight": 0.2, "data_source": "历史类似事件、事件性质"},
            {"name": "解决概率", "weight": 0.15, "data_source": "谈判进展、政策应对"},
            {"name": "替代事件", "weight": 0.1, "data_source": "新突发事件强度比较"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "估值重构": {
        "logic_type": "估值重构",
        "dimensions": [
            {"name": "估值位置", "weight": 0.25, "data_source": "PE/PB 历史分位数"},
            {"name": "重估催化剂", "weight": 0.25, "data_source": "资金流入、评级上调、政策变化"},
            {"name": "基本面支撑", "weight": 0.2, "data_source": "财报数据、盈利预期"},
            {"name": "流动性环境", "weight": 0.15, "data_source": "利率数据、资金面"},
            {"name": "市场情绪", "weight": 0.15, "data_source": "搜索指数、讨论热度"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "成本反转": {
        "logic_type": "成本反转",
        "dimensions": [
            {"name": "成本趋势", "weight": 0.3, "data_source": "原材料价格、大宗商品价格"},
            {"name": "传导效率", "weight": 0.2, "data_source": "毛利率数据、定价权变化"},
            {"name": "需求配合", "weight": 0.2, "data_source": "销量数据、利润数据"},
            {"name": "替代品比较", "weight": 0.15, "data_source": "替代技术成本数据"},
            {"name": "时间性", "weight": 0.15, "data_source": "产能利用率、成本曲线"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "技术革命": {
        "logic_type": "技术革命",
        "dimensions": [
            {"name": "技术可行性", "weight": 0.25, "data_source": "学术论文、测试数据、专利"},
            {"name": "商业化进度", "weight": 0.25, "data_source": "产品销量、收入数据、用户增长"},
            {"name": "竞争格局", "weight": 0.2, "data_source": "竞品发布、专利对比"},
            {"name": "监管环境", "weight": 0.15, "data_source": "政策文件、监管表态"},
            {"name": "技术壁垒", "weight": 0.15, "data_source": "新版本发布、性能提升"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "竞争格局变化": {
        "logic_type": "竞争格局变化",
        "dimensions": [
            {"name": "格局确定性", "weight": 0.25, "data_source": "市场份额变化、新进入者"},
            {"name": "龙头确认", "weight": 0.25, "data_source": "龙头财报、管理层变动"},
            {"name": "政策风险", "weight": 0.2, "data_source": "监管文件、处罚公告"},
            {"name": "海外竞争", "weight": 0.15, "data_source": "外资进入、进口数据"},
            {"name": "合并影响", "weight": 0.15, "data_source": "合并公告、反垄断审查"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
    "制度变革": {
        "logic_type": "制度变革",
        "dimensions": [
            {"name": "变革确定性", "weight": 0.25, "data_source": "政策文件、试点进展"},
            {"name": "制度有效性", "weight": 0.25, "data_source": "实施细则、历史类似制度"},
            {"name": "市场适应性", "weight": 0.2, "data_source": "交易量变化、流动性数据"},
            {"name": "外部影响", "weight": 0.15, "data_source": "国际规则变化"},
            {"name": "执行偏差", "weight": 0.15, "data_source": "监管公告、政策调整"},
        ],
        "version": 1,
        "created_at": None,
        "failure_count": 0,
    },
}


class FrameworkCache:
    """
    Caches evaluation frameworks by logic type.

    Key: logic category string (e.g., "产业趋势")
    Value: framework dict with dimensions, weights, version
    """

    def __init__(self, storage_path: Optional[str] = None):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self.storage_path = storage_path

        # Initialize with default frameworks
        for category, framework in DEFAULT_FRAMEWORKS.items():
            self._cache[category] = framework.copy()

        # Load persisted cache if available
        if self.storage_path:
            self._load()

    def get(self, category: str) -> Optional[Dict[str, Any]]:
        """Get cached framework for a logic category."""
        return self._cache.get(category)

    def put(self, category: str, framework: Dict[str, Any]) -> None:
        """Cache a new or updated framework."""
        self._cache[category] = framework
        if self.storage_path:
            self._save()

    def invalidate(self, category: str) -> None:
        """Invalidate a cached framework (e.g., after 5 consecutive failures)."""
        if category in self._cache:
            del self._cache[category]
            logger.info(f"[FrameworkCache] invalidated framework for {category}")

    def increment_failure(self, category: str, max_failures: int = 5) -> bool:
        """
        Increment failure count for a framework.
        Returns True if framework should be invalidated.
        """
        framework = self._cache.get(category)
        if not framework:
            return True

        framework["failure_count"] = framework.get("failure_count", 0) + 1
        if framework["failure_count"] >= max_failures:
            self.invalidate(category)
            return True
        return False

    def reset_failure(self, category: str) -> None:
        """Reset failure count when framework performs well."""
        framework = self._cache.get(category)
        if framework:
            framework["failure_count"] = 0

    def list_categories(self) -> List[str]:
        """List all cached framework categories."""
        return list(self._cache.keys())

    def _load(self) -> None:
        """Load cached frameworks from disk."""
        import os
        if os.path.exists(self.storage_path):
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for category, framework in data.items():
                    self._cache[category] = framework

    def _save(self) -> None:
        """Persist cached frameworks to disk."""
        import os
        os.makedirs(os.path.dirname(self.storage_path) or ".", exist_ok=True)
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(self._cache, f, ensure_ascii=False, indent=2, default=str)
