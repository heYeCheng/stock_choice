/**
 * Type definitions for Sector Logic Engine frontend.
 */

// === Macro Types ===

export interface MacroContext {
  macro_thesis_score: number;
  macro_state: 'loose' | 'neutral' | 'tight';
  summary: string;
  dimension_scores: Record<string, number>;
}

export interface PolymarketItem {
  market_id: string;
  title: string;
  probability: number;
  change_24h: number;
  volume: number;
}

export interface MacroSectorAdjustment {
  sector: string;
  adjustment: number;
  sensitivity: number;
}

// === Sector Logic Types ===

export interface SectorLogicResult {
  sector: string;
  snapshot_date: string;
  sector_logic_strength: number;
  sector_dominant_logic_id: string | null;
  sector_dominant_logic_title: string | null;
  sector_dominant_logic_category: string | null;
  sector_lifecycle_stage: string;
  sector_lifecycle_status: string;
  sector_strength_trend: string;
  radar_logic: number;
  radar_fundamental: number;
  radar_technical: number;
  radar_capital_flow: number;
  radar_sentiment: number;
  sector_thesis_score: number;
  sector_price_score: number;
  sector_macro_adjustment: number;
  sector_logic_strength_framework: DimensionScore[];
}

export interface DimensionScore {
  name: string;
  weight: number;
  data_source: string;
  score: number;
}

export interface TradingLogic {
  logic_id: string;
  sector: string;
  title: string;
  description: string;
  category: string;
  logic_thesis_score: number;
  logic_price_score: number;
  logic_strength: number;
  logic_strength_trend: string;
  status: string;
  identified_date: string;
  logic_strength_framework?: DimensionScore[];
}

export interface IssueEntry {
  id: string;
  sector: string;
  logic_id: string;
  risk_factor: string;
  signal_summary: string;
  auto_action: string;
  suggestion: string;
  status: 'active' | 'monitoring' | 'resolved';
  severity: number;
  created_date: string;
}

export interface LogicFlipEvent {
  event_type: string;
  flip_type: 'dominant_collapse' | 'new_emergence' | 'price_divergence' | 'dominant_change';
  sector: string;
  logic_id: string | null;
  old_logic_category: string | null;
  old_logic_strength: number;
  new_logic_category: string | null;
  new_logic_strength: number | null;
  confidence: number;
  detected_date: string;
  action_hint: {
    suggestion: string;
    reason: string;
  };
}

export interface LifecycleState {
  logic_id: string;
  status: 'emerging' | 'dominant' | 'secondary' | 'fading' | 'dead';
  stage: 'discovery' | 'tracking' | 'monitoring' | 'confirmation' | 'output';
  strength_history: number[];
  strength_trend: 'increasing' | 'stable' | 'declining';
  last_transition: string | null;
  last_updated: string;
}

// === Stock Selection Types ===

export interface StockRadarScores {
  logic: number;
  fundamental: number;
  technical: number;
  sentiment: number;
}

export interface StockResult {
  stock_code: string;
  analysis_date: string | null;
  stock_radar_scores: StockRadarScores;
  stock_thesis_score: number;
  sector_logic_strength: number | null;
  sector: string;
  final_result: 'pass' | 'pass_with_concerns' | 'fail';
  dimension_results: Record<string, { result: string; checks_passed: number; total_checks: number; reasons: string[] }>;
  tier: '重点关注' | '观察名单' | '其余';
  action_hint: string;
  color: string;
  description: string;
  reason: string;
  recommend_score: number;
  position_size: string;
  stop_loss: string;
  time_horizon: string;
}

export interface TierGroup {
  tier: '重点关注' | '观察名单' | '其余';
  stocks: StockResult[];
  count: number;
  direction: string;
  position_size: string;
}

export interface SelectionResult {
  recommendations: StockResult[];
  tiers: Record<string, StockResult[]>;
  macro_switch_status: {
    triggered: boolean;
    severity: string;
    reason: string;
    downgrade_actions: Array<{ action: string; description?: string }>;
  };
  total_count: number;
}

// === Sector List ===

export const SECTOR_LOGIC_COLORS: Record<string, string> = {
  '产业趋势': '#3B82F6',
  '政策驱动': '#22C55E',
  '供需周期': '#EAB308',
  '流动性': '#A855F7',
  '事件驱动': '#EF4444',
  '估值重构': '#06B6D4',
  '成本反转': '#92400E',
  '技术革命': '#EC4899',
  '竞争格局变化': '#15803D',
  '制度变革': '#6B7280',
};

export const TIER_COLORS = {
  '重点关注': '#EF4444',
  '观察名单': '#F59E0B',
  '其余': '#6B7280',
};

export const MACRO_STATE_CONFIG = {
  loose: { color: '#22C55E', label: '宽松', icon: '🟢' },
  neutral: { color: '#EAB308', label: '中性', icon: '🟡' },
  tight: { color: '#EF4444', label: '紧缩', icon: '🔴' },
};
