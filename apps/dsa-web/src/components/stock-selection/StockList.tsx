/**
 * StockList: displays stocks grouped by tier.
 */

import { Card } from '../../components/common/Card';
import { Badge } from '../../components/common/Badge';
import { TIER_COLORS } from '../../types/sectorLogic';
import type { StockResult } from '../../types/sectorLogic';
import { RadarChartComponent } from '../sector-logic/RadarChart';

interface StockListProps {
  stocks: StockResult[];
  onSelect: (code: string) => void;
}

export function StockList({ stocks, onSelect }: StockListProps) {
  if (stocks.length === 0) {
    return <Card className="p-6 text-center text-muted-foreground">暂无股票</Card>;
  }

  return (
    <div className="space-y-3">
      {stocks.map((stock) => (
        <div
          key={stock.stock_code}
          className="cursor-pointer hover:shadow-md transition-shadow"
          onClick={() => onSelect(stock.stock_code)}
        >
        <Card className="p-4">
          <div className="flex items-start justify-between gap-4">
            {/* Stock info */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-lg">{stock.stock_code}</span>
                <Badge
                  className="text-xs"
                  style={{ backgroundColor: TIER_COLORS[stock.tier as keyof typeof TIER_COLORS], color: 'white' }}
                >
                  {stock.tier}
                </Badge>
              </div>
              <div className="flex items-center gap-3 mt-1 text-xs text-muted-foreground">
                <span>板块: {stock.sector}</span>
                <span>Buffett: {stock.final_result}</span>
              </div>
              <div className="mt-2 flex items-center gap-4">
                <div>
                  <div className="text-xs text-muted-foreground">推荐分数</div>
                  <div className="text-xl font-bold" style={{ color: TIER_COLORS[stock.tier as keyof typeof TIER_COLORS] }}>
                    {stock.recommend_score.toFixed(2)}
                  </div>
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">综合评分</div>
                  <div className="text-xl font-bold">{stock.stock_thesis_score.toFixed(2)}</div>
                </div>
              </div>
              {stock.action_hint && (
                <div className="mt-2 text-xs text-muted-foreground">
                  建议: {stock.action_hint}
                </div>
              )}
            </div>

            {/* Mini radar */}
            <div className="w-28 h-28 flex-shrink-0">
              <RadarChartComponent
                dimensions={Object.entries(stock.stock_radar_scores).map(([name, score]) => ({
                  name: { logic: '逻辑面', fundamental: '基本面', technical: '技术面', sentiment: '情绪面' }[name] || name,
                  score,
                }))}
                height={112}
                color={TIER_COLORS[stock.tier as keyof typeof TIER_COLORS]}
                showGrid={false}
              />
            </div>
          </div>
        </Card>
        </div>
      ))}
    </div>
  );
}
