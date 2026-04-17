/**
 * Sector Logic React Query hooks.
 * Provides cached data fetching with React Query.
 */

import { useQuery } from '@tanstack/react-query';
import {
  fetchMacroResult,
  fetchSectors,
  fetchSectorResult,
  fetchFlipEvents,
  fetchIssueQueue,
  fetchSelection,
  fetchStockDetail,
} from '../api/sectorLogic';

export function useMacroData(dateStr: string) {
  return useQuery({
    queryKey: ['macro', dateStr],
    queryFn: () => fetchMacroResult(dateStr),
    staleTime: 1000 * 60 * 30,
    retry: 2,
  });
}

export function useSectorList() {
  return useQuery({
    queryKey: ['sectors'],
    queryFn: () => fetchSectors(),
    staleTime: 1000 * 60 * 30,
  });
}

export function useSectorResult(sector: string, dateStr: string) {
  return useQuery({
    queryKey: ['sector-result', sector, dateStr],
    queryFn: () => fetchSectorResult(sector, dateStr),
    staleTime: 1000 * 60 * 30,
    enabled: !!sector,
    retry: 2,
  });
}

export function useFlipEvents(sector: string) {
  return useQuery({
    queryKey: ['flip-events', sector],
    queryFn: () => fetchFlipEvents(sector),
    staleTime: 1000 * 60 * 5,
    enabled: !!sector,
  });
}

export function useIssueQueue(sector: string) {
  return useQuery({
    queryKey: ['issue-queue', sector],
    queryFn: () => fetchIssueQueue(sector),
    staleTime: 1000 * 60 * 5,
    enabled: !!sector,
  });
}

export function useSelectionResult(dateStr: string) {
  return useQuery({
    queryKey: ['selection', dateStr],
    queryFn: () => fetchSelection(dateStr),
    staleTime: 1000 * 60 * 30,
    retry: 2,
  });
}

export function useStockDetail(code: string, dateStr: string) {
  return useQuery({
    queryKey: ['stock-detail', code, dateStr],
    queryFn: () => fetchStockDetail(code, dateStr),
    staleTime: 1000 * 60 * 30,
    enabled: !!code,
    retry: 2,
  });
}
