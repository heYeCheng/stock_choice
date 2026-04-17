/**
 * LogicTrackerPage: sector logic tracking with macro dashboard and sector details.
 */

import { useEffect, useCallback } from 'react';
import { useSectorLogicStore } from '../stores/useSectorLogicStore';
import { MacroDashboard } from '../components/macro/MacroDashboard';
import { LogicCard } from '../components/sector-logic/LogicCard';
import { RadarChartComponent } from '../components/sector-logic/RadarChart';
import { LifecycleIndicator } from '../components/sector-logic/LifecycleIndicator';
import { IssueQueueTable } from '../components/sector-logic/IssueQueueTable';
import { PageHeader } from '../components/common/PageHeader';
import { Loading } from '../components/common/Loading';

const TOP_SECTORS = [
  'AI/算力', '半导体', '光伏', '新能源车', 'CPO/光通信模块',
  '医药/创新药', '消费', '金融', '黄金', '电力/公用事业',
  '房地产', '军工', '化工', '机械', '食品饮料',
];

export function LogicTrackerPage() {
  const {
    selectedSector, selectedDate, macroContext, sectorResult,
    issueQueue, macroLoading, sectorLoading, macroError, sectorError,
    selectSector, selectDate, fetchMacro, fetchSector,
    fetchIssueQueue,
  } = useSectorLogicStore();

  const fetchData = useCallback(() => {
    fetchMacro();
    if (selectedSector) fetchSector();
    if (selectedSector) fetchIssueQueue();
  }, [selectedSector, selectedDate, fetchMacro, fetchSector, fetchIssueQueue]);

  useEffect(() => { fetchData(); }, [fetchData]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="板块逻辑追踪"
        description="追踪板块主导逻辑的强度、生命周期和翻转事件"
      />

      {/* Controls */}
      <div className="flex flex-wrap items-center gap-4">
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">板块</label>
          <select
            value={selectedSector || ''}
            onChange={(e) => selectSector(e.target.value)}
            className="px-3 py-2 rounded-md border bg-background text-sm min-w-[192px]"
          >
            <option value="">选择板块</option>
            {TOP_SECTORS.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">日期</label>
          <input
            type="date"
            value={selectedDate}
            onChange={(e) => selectDate(e.target.value)}
            className="px-3 py-2 rounded-md border bg-background text-sm"
          />
        </div>
      </div>

      {/* Error display */}
      {(macroError || sectorError) && (
        <div className="p-3 rounded-md bg-red-500/10 text-red-500 text-sm">
          {macroError && <div>宏观数据错误: {macroError}</div>}
          {sectorError && <div>板块数据错误: {sectorError}</div>}
        </div>
      )}

      {/* Macro Dashboard */}
      <MacroDashboard macro={macroContext} loading={macroLoading} />

      {/* Loading */}
      {sectorLoading && <Loading />}

      {/* Sector Details */}
      {sectorResult && !sectorLoading && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left: Logic info */}
          <div className="lg:col-span-2 space-y-6">
            {/* Logic Card */}
            {sectorResult.sector_dominant_logic_title && (
              <div>
                <h2 className="text-lg font-semibold mb-3">主导逻辑</h2>
                <LogicCard
                  logic={{
                    logic_id: sectorResult.sector_dominant_logic_id || '',
                    sector: sectorResult.sector,
                    title: sectorResult.sector_dominant_logic_title,
                    description: `${sectorResult.sector} ${sectorResult.sector_dominant_logic_category || '未知逻辑'}`,
                    category: sectorResult.sector_dominant_logic_category || '未知',
                    logic_thesis_score: sectorResult.sector_logic_strength,
                    logic_price_score: sectorResult.sector_price_score,
                    logic_strength: sectorResult.sector_logic_strength,
                    logic_strength_trend: sectorResult.sector_strength_trend,
                    status: sectorResult.sector_lifecycle_status,
                    identified_date: sectorResult.snapshot_date,
                  }}
                  dimensions={sectorResult.sector_logic_strength_framework}
                />
              </div>
            )}

            {/* Issue Queue */}
            {issueQueue.length > 0 && (
              <div>
                <h2 className="text-lg font-semibold mb-3">排查清单</h2>
                <IssueQueueTable issues={issueQueue} />
              </div>
            )}
          </div>

          {/* Right: Radar + Lifecycle */}
          <div className="space-y-6">
            {/* Radar Chart */}
            <div>
              <h2 className="text-lg font-semibold mb-3">板块雷达</h2>
              <RadarChartComponent
                dimensions={[
                  { name: '逻辑面', score: sectorResult.radar_logic },
                  { name: '基本面', score: sectorResult.radar_fundamental },
                  { name: '技术面', score: sectorResult.radar_technical },
                  { name: '资金面', score: sectorResult.radar_capital_flow },
                  { name: '情绪面', score: sectorResult.radar_sentiment },
                ]}
                height={280}
              />
              <div className="text-center text-sm text-muted-foreground mt-2">
                综合评分: {sectorResult.sector_logic_strength.toFixed(2)} / 1.0
              </div>
            </div>

            {/* Lifecycle */}
            <LifecycleIndicator
              stage={sectorResult.sector_lifecycle_stage}
              status={sectorResult.sector_lifecycle_status}
              strength={sectorResult.sector_logic_strength}
              trend={sectorResult.sector_strength_trend}
              lastUpdated={sectorResult.snapshot_date}
            />
          </div>
        </div>
      )}

      {/* Empty state */}
      {!selectedSector && !sectorLoading && (
        <div className="text-center py-12 text-muted-foreground">
          请选择一个板块查看详情
        </div>
      )}
    </div>
  );
}
