/**
 * Stock Selection Store (Zustand).
 */

import { create } from 'zustand';
import type { StockResult, SelectionResult } from '../types/sectorLogic';
import { fetchSelection, fetchStockDetail } from '../api/sectorLogic';

interface StockSelectionState {
  selectedDate: string;
  selectionResult: SelectionResult | null;
  selectedStock: StockResult | null;
  loading: boolean;
  error: string | null;
  activeTier: '重点关注' | '观察名单' | '其余';

  selectDate: (date: string) => void;
  setActiveTier: (tier: '重点关注' | '观察名单' | '其余') => void;
  fetchSelection: () => Promise<void>;
  fetchStockDetail: (code: string) => Promise<void>;
  clearSelectedStock: () => void;
}

export const useStockSelectionStore = create<StockSelectionState>((set, get) => ({
  selectedDate: new Date().toISOString().split('T')[0],
  selectionResult: null,
  selectedStock: null,
  loading: false,
  error: null,
  activeTier: '重点关注',

  selectDate: (date) => set({ selectedDate: date, selectionResult: null }),
  setActiveTier: (tier) => set({ activeTier: tier }),

  fetchSelection: async () => {
    set({ loading: true, error: null });
    try {
      const result = await fetchSelection(get().selectedDate);
      set({ selectionResult: result, loading: false });
    } catch (err: unknown) {
      set({ error: err instanceof Error ? err.message : '获取选股数据失败', loading: false });
    }
  },

  fetchStockDetail: async (code) => {
    try {
      const detail = await fetchStockDetail(code, get().selectedDate);
      set({ selectedStock: detail });
    } catch {
      // Silently fail
    }
  },

  clearSelectedStock: () => set({ selectedStock: null }),
}));
