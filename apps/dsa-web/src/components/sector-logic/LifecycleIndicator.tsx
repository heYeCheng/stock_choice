/**
 * LifecycleIndicator: displays the 5-stage lifecycle progress.
 */

import { Badge } from '../../components/common/Badge';
import { Card } from '../../components/common/Card';

const STAGES = ['discovery', 'tracking', 'monitoring', 'confirmation', 'output'];
const STAGE_LABELS: Record<string, string> = {
  discovery: '发现期',
  tracking: '追踪期',
  monitoring: '监控期',
  confirmation: '确认期',
  output: '输出期',
};

const STATUS_LABELS: Record<string, string> = {
  emerging: '新兴',
  dominant: '主导',
  secondary: '次要',
  fading: '衰退',
  dead: '终止',
};

interface LifecycleIndicatorProps {
  stage: string;
  status: string;
  strength: number;
  trend: string;
  lastUpdated?: string;
  history?: number[];
}

export function LifecycleIndicator({ stage, status, strength, trend, lastUpdated, history }: LifecycleIndicatorProps) {
  const currentIdx = STAGES.indexOf(stage);

  const trendIcon = trend === 'increasing' ? '↑' : trend === 'declining' ? '↓' : '→';
  const trendLabel = trend === 'increasing' ? '增强' : trend === 'declining' ? '减弱' : '稳定';
  const trendColor = trend === 'increasing' ? '#22C55E' : trend === 'declining' ? '#EF4444' : '#6B7280';

  return (
    <Card className="p-4">
      <h3 className="text-sm font-semibold mb-4">逻辑生命周期</h3>

      {/* Stage progress bar */}
      <div className="flex items-center gap-1 mb-4">
        {STAGES.map((s, i) => {
          const isCompleted = i < currentIdx;
          const isCurrent = i === currentIdx;
          return (
            <div key={s} className="flex items-center flex-1">
              <div
                className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold transition-all"
                style={{
                  backgroundColor: isCurrent ? 'hsl(var(--primary))' : isCompleted ? '#22C55E' : 'hsl(var(--muted))',
                  color: isCurrent || isCompleted ? 'white' : 'hsl(var(--muted-foreground))',
                }}
              >
                {isCompleted ? '✓' : i + 1}
              </div>
              {i < STAGES.length - 1 && (
                <div
                  className="flex-1 h-1 mx-1 rounded-full"
                  style={{ backgroundColor: i < currentIdx ? '#22C55E' : 'hsl(var(--muted))' }}
                />
              )}
            </div>
          );
        })}
      </div>

      {/* Stage labels */}
      <div className="flex justify-between mb-3">
        {STAGES.map((s) => (
          <span key={s} className="text-[10px] text-center w-12 text-muted-foreground">
            {STAGE_LABELS[s]}
          </span>
        ))}
      </div>

      {/* Current status info */}
      <div className="space-y-2 text-sm border-t border-border/50 pt-3">
        <div className="flex justify-between">
          <span className="text-muted-foreground">状态</span>
          <Badge variant={status === 'dominant' ? 'danger' : status === 'fading' ? 'info' : 'default'}>
            {STATUS_LABELS[status] || status}
          </Badge>
        </div>
        <div className="flex justify-between">
          <span className="text-muted-foreground">强度</span>
          <span className="font-mono font-bold">{strength.toFixed(2)}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-muted-foreground">趋势</span>
          <span style={{ color: trendColor }}>{trendIcon} {trendLabel}</span>
        </div>
        {lastUpdated && (
          <div className="flex justify-between">
            <span className="text-muted-foreground">更新</span>
            <span className="text-muted-foreground text-xs">{lastUpdated}</span>
          </div>
        )}
      </div>

      {/* Strength history mini-chart */}
      {history && history.length > 1 && (
        <div className="mt-3 border-t border-border/50 pt-3">
          <div className="flex items-end gap-px h-8">
            {history.slice(-20).map((v, i) => (
              <div
                key={i}
                className="flex-1 rounded-t-sm transition-all"
                style={{
                  height: `${Math.max(10, v * 100)}%`,
                  backgroundColor: v >= 0.6 ? '#22C55E' : v >= 0.4 ? '#EAB308' : '#EF4444',
                }}
                title={`强度: ${v.toFixed(2)}`}
              />
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
