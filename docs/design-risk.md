# 设计风险

本文档整理 sector-logic skill 重构中的关键设计风险点，并给出具体实现方案。

## 1. LLM 成本控制缺失（高风险）

### 问题根源分析
当前设计中 LLM 调用点多达 12 个关键位置：
- MacroAnalyzer：宏观评估（每周 1 次 × 3 维度）
- LogicExtractor：逻辑提取（每日 × 15 板块）
- StrengthEvaluator：强度计算（每日 × 15 板块 × 5 维度）
- RiskScanner：风险扫描（每日 × 15 板块）
- OperationSuggester：操作建议生成（每日 1 次）

**量化估算**：
- 假设 GPT-4 平均每次调用：输入 2000 token，输出 500 token
- 每日总调用：15 × (1+1+5+1) + 1 × 3 + 1 × 1 = 15 × 8 + 3 + 1 = 124 次
- 月均调用：124 × 20 = 2480 次
- 月均 Token 消耗：2480 × 2500 = 6.2M tokens
- 月均成本：GPT-4 ($0.03/1K input, $0.06/1K output) ≈ $186 / 月

### 可量化指标
```
LLM 成本 KPI:
├── 月均 Token 消耗: < 5M tokens/月 (目标: 降低 20%)
├── 单次调用成本: < $0.05/调用 (目标: 降低 30%)
├── 缓存命中率: > 80% (目标: 减少重复调用)
├── 降级触发率: < 5% (目标: 保证服务可用性)
└── 模型选择准确率: > 95% (目标: 智能路由到最优模型)
```

### 可衡量效果
- 成本监控 Dashboard：实时显示 Token 消耗、调用频率、成本趋势
- A/B 测试框架：对比不同模型的准确性 vs 成本
- 缓存效果评估：测量缓存命中率对响应时间和成本的影响

### 具体实现方案
```python
# src/sector_logic/services/cost_optimizer.py

class LLMCostOptimizer:
    """LLM 成本优化器"""

    def __init__(self):
        self.token_budget = 5_000_000  # 月预算
        self.current_usage = 0
        self.cache = TTLCache(maxsize=1000, ttl=3600)  # 1 小时缓存

    def should_use_cache(self, prompt_hash: str, similarity_threshold: float = 0.85) -> bool:
        """判断是否使用缓存"""
        if prompt_hash in self.cache:
            cached_result = self.cache[prompt_hash]
            similarity = self._calculate_similarity(cached_result['prompt'], current_prompt)
            return similarity > similarity_threshold
        return False

    def select_optimal_model(self, task_complexity: float, budget_remaining: int) -> str:
        """智能模型选择算法"""
        models = {
            'gpt-4': {'cost_per_token': 0.00003, 'accuracy': 0.95, 'speed': 0.7},
            'gpt-3.5-turbo': {'cost_per_token': 0.000002, 'accuracy': 0.85, 'speed': 0.9},
            'claude-3-haiku': {'cost_per_token': 0.000001, 'accuracy': 0.80, 'speed': 0.95}
        }

        cost_weight = 1 - (budget_remaining / self.token_budget)
        accuracy_weight = task_complexity

        best_model = None
        best_score = -1

        for model, specs in models.items():
            score = accuracy_weight * specs['accuracy'] + (1 - cost_weight) * (1 - specs['cost_per_token'] / 0.00003)
            if score > best_score:
                best_score = score
                best_model = model

        return best_model

    def estimate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        """预估调用成本"""
        rates = {
            'gpt-4': {'input': 0.03, 'output': 0.06},
            'gpt-3.5-turbo': {'input': 0.0015, 'output': 0.002},
            'claude-3-haiku': {'input': 0.00025, 'output': 0.00125}
        }
        return (input_tokens * rates[model]['input'] + output_tokens * rates[model]['output']) / 1000
```

1. 缓存层实现
   - 相似度计算：使用 embedding 比较 prompt 相似度
   - TTL 缓存：热点数据 1 小时，宏观数据 7 天
   - 缓存命中率监控：目标 > 80%

2. 模型路由器
   - 任务复杂度自动评估（基于 prompt 长度、关键词）
   - 预算压力动态调整（月剩余预算 < 20% 时强制降级）
   - 准确性阈值：高复杂度任务使用 GPT-4，低复杂度任务使用 GPT-3.5

3. Token 预算管理
   - 月度预算配额：5M tokens
   - 实时监控：每小时检查消耗率
   - 自动降级：超出 80% 预算时启用成本模式

4. 评估周期
   - 每周成本报告：Token 消耗、成本趋势、缓存效果
   - 月度优化评估：模型选择准确率、降级影响分析

## 2. 阈值校准问题（中风险）

### 问题根源分析
当前设计中存在 17 个关键阈值：
- 逻辑强度阈值：emerging→dominant (0.7), dominant→secondary (0.5)
- 翻转检测阈值：dominant_collapse (0.3), new_emergence (0.8 差异)
- Polymarket 概率变化阈值：0.2 (20%)
- 宏观开关阈值：macro_thesis_score < 0.3
- 板块敏感度权重：各板块 0.1-0.9 不等

**量化问题**：
- 阈值来源：专家经验 vs 历史数据验证
- 市场环境变化：2023 年阈值不适用于 2026 年
- 板块异质性：新能源板块 vs 传统板块阈值不同

### 可量化指标
```
阈值校准 KPI:
├── 阈值准确率: > 85% (预测准确性)
├── 校准周期: < 30 天 (适应市场变化)
├── A/B 测试覆盖: > 90% (新阈值验证)
├── 回测胜率: > 55% (历史数据验证)
└── 阈值漂移监控: < 0.1/月 (稳定性指标)
```

### 可衡量效果
- 阈值性能 Dashboard：显示各阈值的预测准确率、假阳性率、假阴性率
- 市场适应性指标：阈值在不同市场环境下的表现对比
- 回测框架：使用历史数据验证阈值效果，计算夏普比率等

### 具体实现方案
```python
# src/sector_logic/services/threshold_calibrator.py

class ThresholdCalibrator:
    """阈值自动校准器"""

    def __init__(self, datastore: DataStore):
        self.datastore = datastore
        self.calibration_window = 90  # 90 天历史数据
        self.min_samples = 30  # 最少样本数

    async def calibrate_logic_strength_thresholds(self, sector: str) -> Dict[str, float]:
        historical_data = await self._get_sector_history(sector, self.calibration_window)
        thresholds = {}
        for transition in ['emerging_to_dominant', 'dominant_to_secondary', 'secondary_to_fading']:
            thresholds[transition] = await self._find_optimal_threshold(historical_data, transition)
        return thresholds

    async def _find_optimal_threshold(self, data: List[Dict], transition: str) -> float:
        from sklearn.metrics import roc_curve, auc
        X = [d['logic_strength'] for d in data]
        y = [1 if d['actual_transition'] == transition else 0 for d in data]
        if len(set(y)) < 2:
            return self._get_default_threshold(transition)
        fpr, tpr, thresholds = roc_curve(y, X)
        youden_j = tpr - fpr
        optimal_idx = np.argmax(youden_j)
        return thresholds[optimal_idx]

    async def validate_threshold_stability(self, threshold: float, window_days: int = 30) -> Dict:
        recent_performance = await self._get_recent_performance(threshold, window_days)
        drift_rate = abs(recent_performance['current'] - recent_performance['baseline']) / recent_performance['baseline']
        stability_score = 1 - min(drift_rate * 10, 1)
        return {
            'drift_rate': drift_rate,
            'stability_score': stability_score,
            'needs_recalibration': drift_rate > 0.1 or stability_score < 0.8
        }

    async def run_ab_test(self, old_threshold: float, new_threshold: float, test_days: int = 7) -> Dict:
        old_results = await self._simulate_with_threshold(old_threshold, test_days)
        new_results = await self._simulate_with_threshold(new_threshold, test_days)
        improvement = new_results['accuracy'] - old_results['accuracy']
        confidence = self._calculate_confidence(old_results, new_results)
        return {
            'old_accuracy': old_results['accuracy'],
            'new_accuracy': new_results['accuracy'],
            'improvement': improvement,
            'confidence': confidence,
            'recommend_adoption': improvement > 0.02 and confidence > 0.9
        }
```

1. 自动校准 Pipeline
   - 每月执行：基于最近 90 天数据重新校准阈值
   - A/B 测试：新阈值先在影子模式运行 7 天
   - 渐进式部署：准确率提升 > 2% 且置信度 > 90% 时采用

2. 阈值监控系统
   - 实时漂移检测：每日计算阈值性能变化
   - 告警机制：漂移率 > 10% 时触发人工复核
   - 历史追踪：保留 2 年阈值变化历史

3. 市场适应性调整
   - 板块特定阈值：新能源 vs 传统行业使用不同阈值
   - 市场环境因子：牛市 vs 熊市动态调整
   - 事件影响校正：重大事件后阈值自动调整

4. 评估周期
   - 每日监控：阈值性能指标
   - 每周报告：校准效果和 A/B 测试结果
   - 月度评估：整体阈值体系健康度

## 3. 跨层数据一致性（中风险）

### 问题根源分析
三层架构独立设计导致的 4 个一致性问题：
1. 宏观调整映射不精确：宏观分数如何精确分配到具体板块
2. 数据时效性不一致：宏观周更 vs 板块个股日更
3. 评估维度重叠：三层都有“技术面”但定义不同
4. 权重组合缺乏理论基础：0.5/0.3/0.2 权重如何验证

**量化影响**：
- 宏观调整误差：±15% (经验估算)
- 时效性偏差：宏观数据可能滞后 1-2 周
- 维度重叠导致双重计算：逻辑面权重被放大

### 可量化指标
```
跨层一致性 KPI:
├── 宏观映射准确率: > 90% (板块调整的预测准确性)
├── 时效性偏差: < 3 天 (数据新鲜度)
├── 维度重叠度: < 20% (评估维度的重复度)
├── 权重组合有效性: > 0.75 (组合权重相关系数)
└── 层间相关性: 0.3-0.7 (合理相关性范围)
```

### 可衡量效果
- 一致性验证 Dashboard：显示各层数据的相关性矩阵、时效性对比
- 宏观映射评估：回测宏观调整对板块表现的预测准确率
- 权重优化指标：使用多目标优化算法找到最优权重组合

### 具体实现方案
```python
# src/sector_logic/services/consistency_validator.py

class ConsistencyValidator:
    """跨层数据一致性验证器"""

    def __init__(self, datastore: DataStore):
        self.datastore = datastore

    async def validate_macro_sector_mapping(self, date: date) -> Dict[str, float]:
        macro_adjustments = await self.datastore.get_macro_adjustments(date)
        actual_performance = await self._get_sector_performance(date, date + timedelta(days=7))
        accuracies = {}
        for sector, adjustment in macro_adjustments.items():
            predicted_direction = 1 if adjustment > 0 else -1
            actual_direction = 1 if actual_performance[sector] > 0 else -1
            accuracies[sector] = 1.0 if predicted_direction == actual_direction else 0.0
        overall_accuracy = np.mean(list(accuracies.values()))
        confidence = self._calculate_mapping_confidence(macro_adjustments, accuracies)
        return {
            'overall_accuracy': overall_accuracy,
            'sector_accuracies': accuracies,
            'mapping_confidence': confidence
        }

    async def check_temporal_consistency(self, date: date) -> Dict[str, float]:
        macro_age = await self._get_data_age('macro', date)
        sector_age = await self._get_data_age('sector', date)
        stock_age = await self._get_data_age('stock', date)
        temporal_drift = 1 - (abs(macro_age - sector_age) / 7 + abs(sector_age - stock_age) / 24) / 2
        return {
            'macro_age_days': macro_age,
            'sector_age_hours': sector_age,
            'stock_age_hours': stock_age,
            'temporal_drift': temporal_drift
        }

    async def detect_dimension_overlap(self) -> Dict[str, float]:
        macro_framework = await self.skill_loader.load_macro_framework()
        sector_framework = await self.skill_loader.load_sector_framework()
        stock_framework = await self.skill_loader.load_stock_framework()
        overlaps = {}
        dimensions = ['logic', 'technical', 'fundamental', 'sentiment']
        for dim in dimensions:
            overlap = self._calculate_dimension_overlap(
                macro_framework.get(dim, []),
                sector_framework.get(dim, []),
                stock_framework.get(dim, [])
            )
            overlaps[f'{dim}_dimension_overlap'] = overlap
        overlaps['overall_overlap'] = np.mean(list(overlaps.values()))
        return overlaps

    async def optimize_layer_weights(self, historical_data: List[Dict]) -> Dict[str, float]:
        from scipy.optimize import minimize

        def objective(weights):
            stock_w, sector_w, macro_w = weights
            predictions = []
            actuals = []
            for data in historical_data:
                prediction = (data['stock_score'] * stock_w + data['sector_score'] * sector_w + data['macro_score'] * macro_w)
                predictions.append(prediction)
                actuals.append(data['actual_return'])
            correlation = np.corrcoef(predictions, actuals)[0, 1]
            return -correlation

        constraints = [
            {'type': 'eq', 'fun': lambda w: sum(w) - 1},
            {'type': 'ineq', 'fun': lambda w: w[0]},
            {'type': 'ineq', 'fun': lambda w: w[1]},
            {'type': 'ineq', 'fun': lambda w: w[2]},
        ]
        bounds = [(0, 1), (0, 1), (0, 1)]
        initial_weights = [0.5, 0.3, 0.2]
        result = minimize(objective, initial_weights, bounds=bounds, constraints=constraints)
        optimized_weights = result.x
        return {
            'stock_weight': optimized_weights[0],
            'sector_weight': optimized_weights[1],
            'macro_weight': optimized_weights[2],
            'optimization_score': -result.fun
        }
```

1. 一致性监控 Pipeline
   - 每日执行：验证宏观映射准确率、时效性一致性
   - 每周执行：维度重叠检测、权重优化
   - 告警机制：准确率 < 85% 时触发人工复核

2. 宏观映射优化
   - 基于历史数据的板块敏感度矩阵
   - 动态调整：重大事件后重新计算映射关系
   - 置信度评分：每个映射关系的可信度评估

3. 时效性同步机制
   - 宏观数据缓存：周更数据在工作日复用
   - 事件触发更新：重大事件立即重采宏观数据
   - 时效性补偿：在权重计算中考虑数据新鲜度

4. 维度去重叠化
   - 明确各层维度定义：宏观关注政策面，板块关注行业逻辑，个股关注公司基本面
   - 交叉验证：确保维度不重叠但相关性合理
   - 权重动态调整：基于维度重叠度自动调整权重

5. 评估周期
   - 每日监控：映射准确率、时效性指标
   - 每周报告：维度重叠分析、权重优化建议
   - 月度评估：整体一致性健康度评分

## 4. Skill 文件管理复杂性（中风险）

### 问题根源分析
45 个配置文件的管理复杂度：
- 版本一致性：修改一个 logic 类型需要同时更新 definition.md、framework.json、risk-template.json
- 依赖关系复杂：Skill 文件间存在隐式依赖（如 framework 引用 risk-template 的字段）
- 测试覆盖不足：Skill 文件变更缺乏自动化验证
- 部署风险：配置文件错误可能导致整个系统崩溃

**量化复杂度**：
- 文件数量：45 个
- 依赖关系：约 100+ 个隐式依赖
- 变更频率：预计每月 5-10 次 Skill 更新

### 可量化指标
```
Skill 管理 KPI:
├── 配置一致性: > 95% (schema 验证通过率)
├── 依赖完整性: > 98% (引用字段存在性)
├── 测试覆盖率: > 90% (Skill 变更的自动化测试)
├── 部署成功率: > 99% (Skill 更新不导致系统错误)
└── 变更周期: < 2 小时 (从修改到部署的时间)
```

### 可衡量效果
- Skill 健康度 Dashboard：显示配置一致性、依赖完整性、测试状态
- 变更追踪系统：记录每次 Skill 修改的影响范围和测试结果
- 自动化验证 Pipeline：每次提交自动验证 Skill 文件

### 具体实现方案
```python
# src/sector_logic/services/skill_validator.py

class SkillValidator:
    """Skill 文件验证器"""

    def __init__(self, skill_loader: SectorLogicSkillLoader):
        self.skill_loader = skill_loader

    async def validate_all_skills(self) -> Dict[str, Any]:
        issues = []
        recommendations = []
        logic_issues = await self._validate_logic_skills()
        issues.extend(logic_issues)
        macro_issues = await self._validate_macro_skills()
        issues.extend(macro_issues)
        stock_issues = await self._validate_stock_skills()
        issues.extend(stock_issues)
        lifecycle_issues = await self._validate_lifecycle_skills()
        issues.extend(lifecycle_issues)
        composite_issues = await self._validate_composite_skills()
        issues.extend(composite_issues)
        dependency_issues = await self._validate_dependencies()
        issues.extend(dependency_issues)
        total_checks = len(issues) + len([r for r in recommendations if 'PASS' in str(r)])
        health_score = 1 - (len(issues) / total_checks) if total_checks > 0 else 1.0
        return {
            'overall_health': health_score,
            'issues': issues,
            'recommendations': recommendations
        }
```

1. Skill 验证 Pipeline
   - 预提交钩子：每次 git commit 前自动验证 Skill 文件
   - CI/CD 集成：GitHub Actions 中包含 Skill 验证步骤
   - 定时检查：每日凌晨验证所有 Skill 文件健康度

2. 依赖关系管理
   - 依赖图构建：自动分析 Skill 文件间的引用关系
   - 影响范围分析：修改一个 Skill 时自动识别受影响的其他文件
   - 版本兼容性检查：确保 Skill 更新不会破坏现有引用

3. 自动化测试框架
   - Skill 单元测试：验证单个 Skill 文件的 schema 合规性
   - 集成测试：验证 Skill 组合后的完整性
   - 回归测试：确保 Skill 更新不破坏现有功能

4. 变更管理流程
   - Skill 变更模板：标准化变更请求格式
   - 评审流程：Skill 修改需要技术评审
   - 回滚机制：一键回滚到上一个稳定版本

5. 监控和告警
   - 健康度监控：实时显示 Skill 文件状态
   - 异常告警：配置错误时立即通知负责人
   - 趋势分析：跟踪 Skill 变更频率和错误率

6. 评估周期
   - 实时监控：每次 Skill 加载时的验证结果
   - 每日报告：Skill 健康度日报
   - 每周评估：变更影响分析和优化建议
   - 月度审计：完整性审查和改进计划
