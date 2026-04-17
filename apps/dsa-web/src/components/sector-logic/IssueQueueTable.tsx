/**
 * IssueQueueTable: displays risk issue entries.
 */

import { Badge } from '../../components/common/Badge';
import { Card } from '../../components/common/Card';
import type { IssueEntry } from '../../types/sectorLogic';

interface IssueQueueTableProps {
  issues: IssueEntry[];
  filter?: 'all' | 'active' | 'monitoring' | 'resolved';
}

const STATUS_CONFIG: Record<string, { label: string; variant: 'danger' | 'default' | 'info' }> = {
  active: { label: '⚠️ 活跃', variant: 'danger' },
  monitoring: { label: '● 监控中', variant: 'default' },
  resolved: { label: '✓ 已解决', variant: 'info' },
};

export function IssueQueueTable({ issues, filter = 'all' }: IssueQueueTableProps) {
  const filtered = filter === 'all' ? issues : issues.filter((i) => i.status === filter);

  if (filtered.length === 0) {
    return (
      <Card className="p-6 text-center text-muted-foreground">
        暂无排查事项
      </Card>
    );
  }

  return (
    <Card className="overflow-hidden">
      <div className="p-3 border-b border-border/50 flex items-center justify-between">
        <h3 className="text-sm font-semibold">排查清单 ({filtered.length} 项)</h3>
      </div>
      <div className="divide-y divide-border/50">
        {filtered.map((issue) => {
          const statusCfg = STATUS_CONFIG[issue.status] || STATUS_CONFIG.active;
          return (
            <div key={issue.id} className="p-3 hover:bg-muted/30 transition-colors">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <Badge variant={statusCfg.variant} className="text-xs">{statusCfg.label}</Badge>
                    <span className="text-sm font-medium truncate">{issue.risk_factor}</span>
                  </div>
                  <p className="text-xs text-muted-foreground line-clamp-2">{issue.signal_summary}</p>
                </div>
                <div className="text-right text-xs space-y-1">
                  <div>动作: {issue.auto_action}</div>
                  <div>建议: <span className="font-medium">{issue.suggestion}</span></div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
