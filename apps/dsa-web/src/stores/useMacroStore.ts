/**
 * Macro Store (Zustand).
 * Manages macro environment state.
 */

import { create } from 'zustand';
import type { MacroContext } from '../types/sectorLogic';
import { fetchMacroResult } from '../api/sectorLogic';

interface MacroState {
  macroContext: MacroContext | null;
  macroLastUpdated: string | null;
  loading: boolean;
  error: string | null;
  selectedDate: string;

  selectDate: (date: string) => void;
  fetchMacro: () => Promise<void>;
  clearError: () => void;
}

export const useMacroStore = create<MacroState>((set, get) => ({
  macroContext: null,
  macroLastUpdated: null,
  loading: false,
  error: null,
  selectedDate: new Date().toISOString().split('T')[0],

  selectDate: (date) => set({ selectedDate: date }),

  fetchMacro: async () => {
    set({ loading: true, error: null });
    try {
      const result = await fetchMacroResult(get().selectedDate);
      set({
        macroContext: result,
        macroLastUpdated: new Date().toISOString(),
        loading: false,
      });
    } catch (err: unknown) {
      set({
        error: err instanceof Error ? err.message : '获取宏观数据失败',
        loading: false,
      });
    }
  },

  clearError: () => set({ error: null }),
}));
