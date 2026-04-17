/**
 * Sector Logic API module — communicates with backend via /api/v1/logic/* endpoints.
 */

import apiClient from './index';
import type {
  MacroContext,
  SectorLogicResult,
  LogicFlipEvent,
  IssueEntry,
  StockResult,
  SelectionResult,
} from '../types/sectorLogic';

// === Macro ===

export async function fetchMacroResult(dateStr: string): Promise<MacroContext | null> {
  const { data } = await apiClient.get(`/api/v1/logic/macro/${dateStr}`);
  return data;
}

// === Sector ===

export async function fetchSectors(): Promise<string[]> {
  const { data } = await apiClient.get('/api/v1/logic/sectors');
  return data;
}

export async function fetchSectorResult(sector: string, dateStr: string): Promise<SectorLogicResult | null> {
  const { data } = await apiClient.get(`/api/v1/logic/sectors/${encodeURIComponent(sector)}/result`, {
    params: { date_str: dateStr },
  });
  return data;
}

export async function fetchFlipEvents(sector: string): Promise<LogicFlipEvent[]> {
  const { data } = await apiClient.get(`/api/v1/logic/sectors/${encodeURIComponent(sector)}/flips`);
  return data;
}

export async function fetchIssueQueue(sector: string): Promise<IssueEntry[]> {
  const { data } = await apiClient.get(`/api/v1/logic/sectors/${encodeURIComponent(sector)}/issues`);
  return data;
}

export async function fetchRadar(sector: string, dateStr: string): Promise<Record<string, number>> {
  const { data } = await apiClient.get(`/api/v1/logic/sectors/${encodeURIComponent(sector)}/radar/${dateStr}`);
  return data;
}

// === Stock Selection ===

export async function fetchSelection(dateStr: string): Promise<SelectionResult | null> {
  const { data } = await apiClient.get('/api/v1/selection/top', { params: { date_str: dateStr } });
  return data;
}

export async function fetchStockDetail(code: string, dateStr: string): Promise<StockResult | null> {
  const { data } = await apiClient.get(`/api/v1/selection/stock/${code}`, {
    params: { date_str: dateStr },
  });
  return data;
}

// === Analysis Trigger ===

export async function triggerAnalysis(dateStr: string): Promise<{ status: string }> {
  const { data } = await apiClient.post('/api/v1/logic/analyze', null, {
    params: { date_str: dateStr },
  });
  return data;
}
