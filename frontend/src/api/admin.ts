import client from './client';
import type { AdminStats, AdminTargetTier, BroadcastSummary } from '@/types/admin';

export const adminApi = {
  getStats: (): Promise<AdminStats> =>
    client.get<AdminStats>('/admin/stats').then((r) => r.data),

  sendBroadcast: (payload: { message: string; target_tier: AdminTargetTier }): Promise<BroadcastSummary> =>
    client.post<BroadcastSummary>('/admin/broadcast', payload).then((r) => r.data),
};
