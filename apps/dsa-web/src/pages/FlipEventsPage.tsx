/**
 * FlipEventsPage: logic flip event history.
 */

import { useEffect, useCallback, useState } from 'react';
import type { LogicFlipEvent } from '../types/sectorLogic';
import { SECTOR_LOGIC_COLORS } from '../types/sectorLogic';
import { PageHeader } from '../components/common/PageHeader';
import { Card } from '../components/common/Card';
import { Badge } from '../components/common/Badge';
import { Loading } from '../components/common/Loading';
import { useSectorLogicStore } from '../stores/useSectorLogicStore';

const FLIP_TYPE_CONFIG: Record<string, { label: string; icon: string; color: string }> = {
  dominant_collapse: { label: '主导瓦解', icon: '🔶', color: '#F59E0B' },
  new_emergence: { label: '新逻辑崛起', icon: '🟢', color: '#22C55E' },
  price_divergence: { label: '价格背离', icon: '📉', color: '#EF4444' },
  dominant_change: { label: '主导切换', icon: '⚡', color: '#EF4444' },
};

const TOP_SECTORS = [
  '全部', 'AI/算力', '半导体', '光伏', '新能源车', 'CPO/光通信模块',
  '医药/创新药', '消费', '金融', '黄金', '电力/公用事业',
  '房地产', '军工', '化工', '机械', '食品饮料',
];

export function FlipEventsPage() {
  const { selectedSector, selectSector, flipEvents, flipLoading, fetchFlipEvents } = useSectorLogicStore();
  const [events, setEvents] = useState<LogicFlipEvent[]>([]);
  const [filterSector, setFilterSector] = useState('全部');

  const loadData = useCallback(() => {
    if (selectedSector) {
      fetchFlipEvents();
    }
  }, [selectedSector, fetchFlipEvents]);

  useEffect(() => { loadData(); }, [loadData]);

  // Use mock data if no real events (for development)
  useEffect(() => {
    if (flipEvents.length > 0) {
      setEvents(flipEvents);
    } else {
      // Generate mock events for demo
      setEvents([
        {
          event_type: 'logic_flip',
          flip_type: 'dominant_change',
          sector: '光伏',
          logic_id: 'logic_2026-04-12_光伏',
          old_logic_category: '成本反转',
          old_logic_strength: 0.28,
          new_logic_category: '政策驱动',
          new_logic_strength: 0.65,
          confidence: 0.78,
          detected_date: '2026-04-12',
          action_hint: {
            suggestion: '观察',
            reason: '新逻辑已确认但仍需观察 2-3 日',
          },
        },
        {
          event_type: 'logic_flip',
          flip_type: 'dominant_collapse',
          sector: '房地产',
          logic_id: 'logic_2026-03-28_房地产',
          old_logic_category: '估值重构',
          old_logic_strength: 0.25,
          new_logic_category: null,
          new_logic_strength: null,
          confidence: 0.85,
          detected_date: '2026-03-28',
          action_hint: {
            suggestion: '减仓',
            reason: '主导逻辑瓦解，建议减仓或离场',
          },
        },
        {
          event_type: 'logic_flip',
          flip_type: 'new_emergence',
          sector: 'AI/算力',
          logic_id: 'logic_2026-04-01_AI/算力',
          old_logic_category: '产业趋势',
          old_logic_strength: 0.55,
          new_logic_category: '技术革命',
          new_logic_strength: 0.72,
          confidence: 0.70,
          detected_date: '2026-04-01',
          action_hint: {
            suggestion: '观察',
            reason: '新逻辑接近超越旧逻辑',
          },
        },
      ]);
    }
  }, [flipEvents]);

  const filtered = filterSector === '全部' ? events : events.filter((e) => e.sector === filterSector);

  return (
    <div className="space-y-6">
      <PageHeader
        title="逻辑翻转事件"
        description="追踪板块主导逻辑的切换与瓦解"
      />

      {/* Filter */}
      <div className="flex flex-wrap gap-2">
        {TOP_SECTORS.map((s) => (
          <button
            key={s}
            onClick={() => {
              setFilterSector(s);
              if (s !== '全部') selectSector(s);
            }}
            className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
              filterSector === s
                ? 'bg-primary text-primary-foreground'
                : 'bg-muted text-muted-foreground hover:bg-muted/80'
            }`}
          >
            {s}
          </button>
        ))}
      </div>

      {flipLoading && <Loading />}

      {/* Event list */}
      <div className="space-y-4">
        {filtered.length === 0 && !flipLoading && (
          <Card className="p-6 text-center text-muted-foreground">
            暂无翻转事件
          </Card>
        )}
        {filtered.map((event, idx) => {
          const cfg = FLIP_TYPE_CONFIG[event.flip_type] || FLIP_TYPE_CONFIG.dominant_change;
          const categoryColor = SECTOR_LOGIC_COLORS[event.old_logic_category || ''] || '#6B7280';
          const newCategoryColor = SECTOR_LOGIC_COLORS[event.new_logic_category || ''] || '#6B7280';
          return (
            <Card key={idx} className="overflow-hidden">
              <div className="p-4">
                {/* Header */}
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <span className="text-lg">{cfg.icon}</span>
                    <h3 className="font-semibold">{event.sector}</h3>
                    <Badge variant={event.confidence > 0.8 ? 'danger' : event.confidence > 0.6 ? 'default' : 'info'}>
                      {cfg.label}
                    </Badge>
                  </div>
                  <div className="text-sm text-muted-foreground">{event.detected_date}</div>
                </div>

                {/* Logic change */}
                <div className="flex items-center gap-3 text-sm">
                  <div>
                    <div className="text-xs text-muted-foreground">旧逻辑</div>
                    <div className="font-medium" style={{ color: categoryColor }}>
                      {event.old_logic_category || '未知'}
                    </div>
                    <div className="text-xs">{event.old_logic_strength.toFixed(2)}</div>
                  </div>
                  <div className="text-muted-foreground">→</div>
                  <div>
                    <div className="text-xs text-muted-foreground">新逻辑</div>
                    <div className="font-medium" style={{ color: newCategoryColor }}>
                      {event.new_logic_category || '无'}
                    </div>
                    <div className="text-xs">{event.new_logic_strength?.toFixed(2) ?? '-'}</div>
                  </div>
                  <div className="ml-auto text-right">
                    <div className="text-xs text-muted-foreground">置信度</div>
                    <div className="font-bold">{Math.round(event.confidence * 100)}%</div>
                  </div>
                </div>

                {/* Action hint */}
                <div className="mt-3 p-2 bg-muted/30 rounded text-xs text-muted-foreground">
                  建议: {event.action_hint.suggestion} — {event.action_hint.reason}
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
