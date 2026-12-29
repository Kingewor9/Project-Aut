export type AdminTargetTier = 'all' | 'free' | 'starter' | 'pro' | 'agency';

export interface TierCounts {
  free: number;
  starter: number;
  pro: number;
  agency: number;
}

export interface BroadcastSummary {
  id: string;
  message: string;
  target_tier: AdminTargetTier;
  total_targets: number;
  sent_count: number;
  failed_count: number;
  created_at: string;
}

export interface AdminStats {
  total_users: number;
  total_channels: number;
  active_channels: number;
  total_content_generated: number;
  content_generated_today: number;
  tier_counts: TierCounts;
  recent_broadcasts: BroadcastSummary[];
}
