/**
 * StockSelectionPage: comprehensive stock selection with tier tabs.
 */

import { useEffect, useCallback } from 'react';
import { useStockSelectionStore } from '../stores/useStockSelectionStore';
import { TierTabs } from '../components/stock-selection/TierTabs';
import { StockList } from '../components/stock-selection/StockList';
import { PageHeader } from '../components/common/PageHeader';
import { Loading } from '../components/common/Loading';
import { Badge } from '../components/common/Badge';

export function StockSelectionPage() {
  const {
    selectedDate, selectionResult, selectedStock, loading, error, activeTier,
    selectDate, setActiveTier, fetchSelection, fetchStockDetail, clearSelectedStock,
  } = useStockSelectionStore();

  const loadData = useCallback(() => {
    fetchSelection();
  }, [selectedDate, fetchSelection]);

  useEffect(() => { loadData(); }, [loadData]);

  const tierCounts = {
    '重点关注': selectionResult?.tiers?.['重点关注']?.length || 0,
    '观察名单': selectionResult?.tiers?.['观察名单']?.length || 0,
    '其余': selectionResult?.tiers?.['其余']?.length || 0,
  };

  const currentStocks = selectionResult?.tiers?.[activeTier] || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="综合选股"
        description="基于三层评分体系的股票筛选"
      />

      {/* Controls */}
      <div className="flex flex-wrap items-center gap-4">
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">日期</label>
          <input
            type="date"
            value={selectedDate}
            onChange={(e) => selectDate(e.target.value)}
            className="px-3 py-2 rounded-md border bg-background text-sm"
          />
        </div>
        <button
          onClick={loadData}
          disabled={loading}
          className="px-4 py-2 rounded-md bg-primary text-primary-foreground text-sm font-medium disabled:opacity-50"
        >
          {loading ? '加载中...' : '刷新数据'}
        </button>
      </div>

      {/* Macro switch warning */}
      {selectionResult?.macro_switch_status?.triggered && (
        <div className="p-4 rounded-md bg-red-500/10 border border-red-500/30">
          <div className="flex items-center gap-2">
            <span className="text-lg">⚠️</span>
            <div>
              <div className="font-medium text-red-500">宏观环境不佳</div>
              <div className="text-sm text-red-500/80">{selectionResult.macro_switch_status.reason}</div>
            </div>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="p-3 rounded-md bg-red-500/10 text-red-500 text-sm">
          {error}
        </div>
      )}

      {/* Tier tabs */}
      {selectionResult && (
        <TierTabs
          active={activeTier}
          counts={tierCounts}
          onChange={(tier) => { setActiveTier(tier); clearSelectedStock(); }}
        />
      )}

      {/* Loading */}
      {loading && <Loading />}

      {/* Stock list */}
      {!loading && selectionResult && (
        <StockList stocks={currentStocks} onSelect={fetchStockDetail} />
      )}

      {/* Empty state */}
      {!loading && !selectionResult && !error && (
        <div className="text-center py-12 text-muted-foreground">
          暂无选股数据，请先运行分析
        </div>
      )}

      {/* Stock detail panel */}
      {selectedStock && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" onClick={clearSelectedStock}>
          <div className="bg-card rounded-xl max-w-lg w-full max-h-[80vh] overflow-auto p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold">{selectedStock.stock_code}</h3>
              <button onClick={clearSelectedStock} className="text-muted-foreground hover:text-foreground">✕</button>
            </div>
            <div className="space-y-3 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">推荐分数</span>
                <span className="font-bold">{selectedStock.recommend_score.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">综合评分</span>
                <span className="font-bold">{selectedStock.stock_thesis_score.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">板块</span>
                <span>{selectedStock.sector}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Buffett 过滤</span>
                <Badge variant={selectedStock.final_result === 'pass' ? 'default' : selectedStock.final_result === 'fail' ? 'danger' : 'info'}>
                  {selectedStock.final_result}
                </Badge>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">仓位建议</span>
                <span>{selectedStock.position_size}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">止损</span>
                <span>{selectedStock.stop_loss}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">时间框架</span>
                <span>{selectedStock.time_horizon}</span>
              </div>

              {/* Radar scores */}
              <div className="pt-3 border-t">
                <div className="font-medium mb-2">雷达图评分</div>
                {Object.entries(selectedStock.stock_radar_scores).map(([key, score]) => {
                  const label = { logic: '逻辑面', fundamental: '基本面', technical: '技术面', sentiment: '情绪面' }[key] || key;
                  return (
                    <div key={key} className="flex justify-between text-xs py-1">
                      <span>{label}</span>
                      <span className="font-mono">{score.toFixed(1)}</span>
                    </div>
                  );
                })}
              </div>

              {/* Dimension reasons */}
              {selectedStock.dimension_results && (
                <div className="pt-3 border-t">
                  <div className="font-medium mb-2">定性检查结果</div>
                  {Object.entries(selectedStock.dimension_results).map(([key, val]) => (
                    <div key={key} className="text-xs py-1">
                      <span className="text-muted-foreground">{key}:</span>{' '}
                      <span className="font-medium">{val.result}</span>
                      {' '}({val.checks_passed}/{val.total_checks})
                      {val.reasons.length > 0 && (
                        <div className="text-muted-foreground mt-0.5">
                          {val.reasons.join('、')}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
