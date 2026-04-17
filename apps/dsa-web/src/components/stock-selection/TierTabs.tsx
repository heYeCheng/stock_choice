/**
 * TierTabs: tab navigation for stock tiers.
 */

import { cn } from '../../utils/cn';
import { TIER_COLORS } from '../../types/sectorLogic';

const TIERS = [
  { key: '重点关注' as const, icon: '🔴', color: TIER_COLORS['重点关注'] },
  { key: '观察名单' as const, icon: '🟠', color: TIER_COLORS['观察名单'] },
  { key: '其余' as const, icon: '⚪', color: TIER_COLORS['其余'] },
];

interface TierTabsProps {
  active: string;
  counts: Record<string, number>;
  onChange: (tier: '重点关注' | '观察名单' | '其余') => void;
}

export function TierTabs({ active, counts, onChange }: TierTabsProps) {
  return (
    <div className="flex gap-2">
      {TIERS.map((tier) => {
        const isActive = active === tier.key;
        const count = counts[tier.key] || 0;
        return (
          <button
            key={tier.key}
            onClick={() => onChange(tier.key)}
            className={cn(
              'px-4 py-2 rounded-lg text-sm font-medium transition-all border',
              isActive
                ? 'border-current shadow-sm'
                : 'border-border/50 text-muted-foreground hover:bg-muted/50'
            )}
            style={{
              color: isActive ? tier.color : undefined,
              backgroundColor: isActive ? `${tier.color}10` : undefined,
            }}
          >
            {tier.icon} {tier.key} ({count})
          </button>
        );
      })}
    </div>
  );
}
