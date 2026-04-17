/**
 * Sector Logic Store (Zustand).
 * Manages sector logic state: macro, sector, lifecycle, flip events, issue queue.
 */

import { create } from 'zustand';
import type {
  MacroContext,
  SectorLogicResult,
  LogicFlipEvent,
  IssueEntry,
  LifecycleState,
} from '../types/sectorLogic';
import {
  fetchMacroResult,
  fetchSectorResult,
  fetchFlipEvents,
  fetchIssueQueue,
} from '../api/sectorLogic';

interface SectorLogicState {
  // Selection
  selectedSector: string | null;
  selectedDate: string;

  // Data
  macroContext: MacroContext | null;
  sectorResult: SectorLogicResult | null;
  flipEvents: LogicFlipEvent[];
  issueQueue: IssueEntry[];
  lifecycleStates: Record<string, LifecycleState>;

  // Loading states
  macroLoading: boolean;
  sectorLoading: boolean;
  flipLoading: boolean;

  // Error states
  macroError: string | null;
  sectorError: string | null;

  // UI state
  klineViewMode: 'simple' | 'detailed';

  // Actions
  selectSector: (sector: string) => void;
  selectDate: (date: string) => void;
  fetchMacro: () => Promise<void>;
  fetchSector: () => Promise<void>;
  fetchFlipEvents: () => Promise<void>;
  fetchIssueQueue: () => Promise<void>;
  setKlineViewMode: (mode: 'simple' | 'detailed') => void;
  clearErrors: () => void;
}

export const useSectorLogicStore = create<SectorLogicState>((set, get) => ({
  // Initial state
  selectedSector: null,
  selectedDate: new Date().toISOString().split('T')[0],
  macroContext: null,
  sectorResult: null,
  flipEvents: [],
  issueQueue: [],
  lifecycleStates: {},
  macroLoading: false,
  sectorLoading: false,
  flipLoading: false,
  macroError: null,
  sectorError: null,
  klineViewMode: 'simple',

  // Actions
  selectSector: (sector) => set({ selectedSector: sector, sectorError: null, sectorResult: null }),
  selectDate: (date) => set({ selectedDate: date }),

  fetchMacro: async () => {
    set({ macroLoading: true, macroError: null });
    try {
      const result = await fetchMacroResult(get().selectedDate);
      set({ macroContext: result, macroLoading: false });
    } catch (err: unknown) {
      set({ macroError: err instanceof Error ? err.message : '获取宏观数据失败', macroLoading: false });
    }
  },

  fetchSector: async () => {
    const { selectedSector, selectedDate } = get();
    if (!selectedSector) return;
    set({ sectorLoading: true, sectorError: null });
    try {
      const result = await fetchSectorResult(selectedSector, selectedDate);
      set({ sectorResult: result, sectorLoading: false });
    } catch (err: unknown) {
      set({ sectorError: err instanceof Error ? err.message : '获取板块数据失败', sectorLoading: false });
    }
  },

  fetchFlipEvents: async () => {
    const { selectedSector } = get();
    if (!selectedSector) return;
    set({ flipLoading: true });
    try {
      const events = await fetchFlipEvents(selectedSector);
      set({ flipEvents: events, flipLoading: false });
    } catch {
      set({ flipLoading: false });
    }
  },

  fetchIssueQueue: async () => {
    const { selectedSector } = get();
    if (!selectedSector) return;
    try {
      const issues = await fetchIssueQueue(selectedSector);
      set({ issueQueue: issues });
    } catch {
      // Silently fail
    }
  },

  setKlineViewMode: (mode) => set({ klineViewMode: mode }),
  clearErrors: () => set({ macroError: null, sectorError: null }),
}));
