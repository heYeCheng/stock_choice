/**
 * MacroDashboard: macro environment overview.
 */

import { Card } from '../../components/common/Card';
import { Badge } from '../../components/common/Badge';
import type { MacroContext } from '../../types/sectorLogic';

interface MacroDashboardProps {
  macro: MacroContext | null;
  loading: boolean;
}

const DIMENSION_LABELS: Record<string, string> = {
  '流动性': '流动性',
  '政策方向': '政策方向',
  '经济周期': '经济周期',
  '中国': '中国',
  '美国': '美国',
  '全球': '全球',
};

export function MacroDashboard({ macro, loading }: MacroDashboardProps) {
  if (loading) {
    return <Card className="p-6 animate-pulse"><div className="h-6 bg-muted rounded w-32" /></Card>;
  }

  if (!macro) {
    return (
      <Card className="p-6 text-center text-muted-foreground">
        暂无宏观数据
      </Card>
    );
  }

  const healthPercent = Math.round(macro.macro_thesis_score * 100);
  const isTight = macro.macro_thesis_score < 0.3;
  const stateLabel = macro.macro_state === 'loose' ? '宽松' : macro.macro_state === 'tight' ? '紧缩' : '中性';

  return (
    <Card className={`overflow-hidden ${isTight ? 'border-red-500/50' : ''}`}>
      {/* Header */}
      <div className={`p-4 border-b ${isTight ? 'bg-red-500/10' : 'bg-muted/30'}`}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-xl">{isTight ? '🔴' : macro.macro_state === 'loose' ? '🟢' : '🟡'}</span>
            <div>
              <h2 className="text-lg font-semibold">宏观环境</h2>
              <span className="text-xs text-muted-foreground">健康度: {healthPercent}%</span>
            </div>
          </div>
          <Badge
            variant={macro.macro_state === 'loose' ? 'default' : macro.macro_state === 'tight' ? 'danger' : 'info'}
          >
            {stateLabel}
          </Badge>
        </div>
        {isTight && (
          <div className="mt-2 text-xs text-red-500 font-medium">
            ⚠️ 宏观环境不佳，建议谨慎操作
          </div>
        )}
      </div>

      {/* Dimension scores */}
      <div className="p-4 space-y-3">
        {Object.entries(macro.dimension_scores).map(([key, score]) => {
          const label = DIMENSION_LABELS[key] || key;
          const pct = Math.round(score * 100);
          const barColor = score >= 0.7 ? '#22C55E' : score >= 0.4 ? '#EAB308' : '#EF4444';
          return (
            <div key={key}>
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm">{label}</span>
                <span className="text-sm font-mono font-bold">{pct}%</span>
              </div>
              <div className="h-2 bg-muted rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{ width: `${pct}%`, backgroundColor: barColor }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {/* Summary */}
      {macro.summary && (
        <div className="p-3 bg-muted/20 border-t border-border/50 text-xs text-muted-foreground">
          {macro.summary}
        </div>
      )}
    </Card>
  );
}
