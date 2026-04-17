/**
 * LogicCard: displays a trading logic with its scores and evidence.
 */

import { Badge } from '../../components/common/Badge';
import { Card } from '../../components/common/Card';
import { SECTOR_LOGIC_COLORS } from '../../types/sectorLogic';
import type { TradingLogic, DimensionScore } from '../../types/sectorLogic';

interface LogicCardProps {
  logic: TradingLogic;
  dimensions?: DimensionScore[];
  compact?: boolean;
}

export function LogicCard({ logic, dimensions, compact }: LogicCardProps) {
  const color = SECTOR_LOGIC_COLORS[logic.category] || '#6B7280';
  const isDominant = logic.status === 'dominant';
  const trendIcon = logic.logic_strength_trend === 'increasing' ? '↑' : logic.logic_strength_trend === 'declining' ? '↓' : '→';
  const trendColor = logic.logic_strength_trend === 'increasing' ? '#22C55E' : logic.logic_strength_trend === 'declining' ? '#EF4444' : '#6B7280';

  if (compact) {
    return (
      <div className="flex items-center gap-3 p-3 rounded-lg border border-border/50 bg-card/50">
        <div className="w-1 h-8 rounded-full" style={{ backgroundColor: color }} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-medium text-sm truncate">{logic.title}</span>
            <Badge variant={isDominant ? 'danger' : 'default'} className="text-xs">
              {isDominant ? '主导' : '次要'}
            </Badge>
          </div>
          <div className="flex items-center gap-3 mt-1 text-xs text-muted-foreground">
            <span>{logic.category}</span>
            <span>强度 {logic.logic_strength.toFixed(2)}</span>
            <span style={{ color: trendColor }}>{trendIcon}</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <Card className="overflow-hidden">
      {/* Header */}
      <div className="p-4 border-b border-border/50">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full" style={{ backgroundColor: color }} />
            <Badge variant={isDominant ? 'danger' : 'default'}>
              {isDominant ? '🟢 主导' : '次要'}
            </Badge>
            <h3 className="text-lg font-semibold">{logic.title}</h3>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold">{logic.logic_strength.toFixed(2)}</div>
            <div className="text-xs text-muted-foreground" style={{ color: trendColor }}>
              {trendIcon} {logic.logic_strength_trend === 'increasing' ? '增强' : logic.logic_strength_trend === 'declining' ? '减弱' : '稳定'}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-4 mt-2 text-xs text-muted-foreground">
          <span>{logic.category}</span>
          <span>识别于 {logic.identified_date}</span>
        </div>
      </div>

      {/* Description */}
      <div className="p-4 text-sm text-muted-foreground border-b border-border/50">
        {logic.description}
      </div>

      {/* Dimensions */}
      {dimensions && dimensions.length > 0 && (
        <div className="p-4 border-b border-border/50">
          <h4 className="text-sm font-medium mb-3">评估维度</h4>
          <div className="space-y-2">
            {dimensions.map((dim) => (
              <div key={dim.name} className="flex items-center gap-3">
                <span className="text-xs w-24 truncate">{dim.name}</span>
                <span className="text-xs font-mono w-8 text-right">{dim.score?.toFixed(0) ?? '-'}</span>
                <div className="flex-1 h-2 bg-muted rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all"
                    style={{ width: `${(dim.score ?? 5) * 10}%`, backgroundColor: color }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Footer */}
      <div className="p-3 bg-muted/30 text-xs text-muted-foreground flex justify-between">
        <span>逻辑类型: {logic.category}</span>
        <span>价格评分: {logic.logic_price_score.toFixed(2)}</span>
      </div>
    </Card>
  );
}
