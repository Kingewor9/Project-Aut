import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  Clock3,
  Layers,
  RefreshCw,
  Send,
  Shield,
  Sparkles,
  Users,
  Zap,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { adminApi } from '@/api/admin';
import type { AdminStats, AdminTargetTier, BroadcastSummary } from '@/types/admin';
import { Button } from '@/components/ui/Button';
import { hapticImpact, hapticNotification } from '@/lib/telegram';
import './AdminPage.css';

const TIER_OPTIONS: Array<{ id: AdminTargetTier; label: string }> = [
  { id: 'all', label: 'All users' },
  { id: 'free', label: 'Free' },
  { id: 'starter', label: 'Starter' },
  { id: 'pro', label: 'Pro' },
  { id: 'agency', label: 'Agency' },
];

export default function AdminPage() {
  const navigate = useNavigate();
  const { user, isLoading: authLoading } = useAuth();
  const [stats, setStats] = React.useState<AdminStats | null>(null);
  const [isLoading, setIsLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [message, setMessage] = React.useState('');
  const [targetTier, setTargetTier] = React.useState<AdminTargetTier>('all');
  const [isSending, setIsSending] = React.useState(false);
  const [broadcastResult, setBroadcastResult] = React.useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const loadStats = React.useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await adminApi.getStats();
      setStats(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load admin metrics.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  React.useEffect(() => {
    if (authLoading) return;
    if (!user?.is_admin) {
      setIsLoading(false);
      return;
    }
    void loadStats();
  }, [authLoading, user?.is_admin, loadStats]);

  const targetCount = React.useMemo(() => {
    if (!stats) return 0;
    if (targetTier === 'all') return stats.total_users;
    return stats.tier_counts[targetTier];
  }, [stats, targetTier]);

  const handleBroadcast = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = message.trim();
    if (!trimmed || isSending) return;
    const audienceLabel = TIER_OPTIONS.find((item) => item.id === targetTier)?.label ?? targetTier;
    if (!window.confirm(`Send this broadcast to ${targetCount} ${audienceLabel.toLowerCase()} user(s)?`)) {
      return;
    }

    setIsSending(true);
    setBroadcastResult(null);
    hapticImpact('medium');
    try {
      const summary: BroadcastSummary = await adminApi.sendBroadcast({
        message: trimmed,
        target_tier: targetTier,
      });
      setMessage('');
      setStats((current) =>
        current
          ? {
              ...current,
              recent_broadcasts: [summary, ...current.recent_broadcasts].slice(0, 10),
            }
          : current,
      );
      setBroadcastResult({
        type: 'success',
        text: `Delivered to ${summary.sent_count} of ${summary.total_targets} user(s)${summary.failed_count ? ` (${summary.failed_count} failed)` : ''}.`,
      });
      hapticNotification('success');
    } catch (err) {
      hapticNotification('error');
      setBroadcastResult({
        type: 'error',
        text: err instanceof Error ? err.message : 'Could not send broadcast.',
      });
    } finally {
      setIsSending(false);
    }
  };

  if (authLoading) {
    return <div className="admin-page admin-page--center">Loading…</div>;
  }

  if (!user?.is_admin) {
    return (
      <div className="admin-page admin-page--center">
        <div className="admin-denied">
          <Shield size={36} />
          <h1>Admin access required</h1>
          <p>This area is restricted to the configured admin Telegram account.</p>
          <Button variant="secondary" onClick={() => navigate('/')}>
            Back to Channels
          </Button>
        </div>
      </div>
    );
  }

  const totalUsers = stats?.total_users ?? 0;
  const tierCards = [
    { key: 'free', label: 'Free', count: stats?.tier_counts.free ?? 0 },
    { key: 'starter', label: 'Starter', count: stats?.tier_counts.starter ?? 0 },
    { key: 'pro', label: 'Pro', count: stats?.tier_counts.pro ?? 0 },
    { key: 'agency', label: 'Agency', count: stats?.tier_counts.agency ?? 0 },
  ] as const;

  return (
    <div className="admin-page">
      <header className="admin-header">
        <div>
          <span className="admin-eyebrow">
            <Shield size={12} /> Admin
          </span>
          <h1 className="admin-title">Platform Overview</h1>
        </div>
        <Button
          variant="secondary"
          size="sm"
          isLoading={isLoading}
          onClick={() => {
            hapticImpact('light');
            void loadStats();
          }}
          leftIcon={<RefreshCw size={14} />}
        >
          Refresh
        </Button>
      </header>

      <div className="admin-body">
        {error && (
          <div className="admin-banner admin-banner--error" role="alert">
            <span>{error}</span>
            <button type="button" onClick={() => void loadStats()}>
              Retry
            </button>
          </div>
        )}

        {isLoading && !stats ? (
          <div className="admin-skeleton-grid" aria-label="Loading metrics">
            {[1, 2, 3, 4, 5].map((item) => (
              <div key={item} className="admin-skeleton-card" />
            ))}
          </div>
        ) : stats ? (
          <>
            <section className="admin-section" aria-labelledby="admin-kpis-title">
              <h2 id="admin-kpis-title" className="admin-section-title">
                Live Metrics
              </h2>
              <div className="admin-kpi-grid">
                <MetricCard
                  icon={<Users size={18} />}
                  label="Total Users"
                  value={stats.total_users}
                />
                <MetricCard
                  icon={<Layers size={18} />}
                  label="Channels Connected"
                  value={stats.total_channels}
                />
                <MetricCard
                  icon={<Zap size={18} />}
                  label="Active Channels"
                  value={stats.active_channels}
                  tone="success"
                />
                <MetricCard
                  icon={<Sparkles size={18} />}
                  label="Content Generated"
                  value={stats.total_content_generated}
                  tone="accent"
                />
                <MetricCard
                  icon={<Clock3 size={18} />}
                  label="Generated Today"
                  value={stats.content_generated_today}
                />
              </div>
            </section>

            <section className="admin-section" aria-labelledby="admin-tiers-title">
              <h2 id="admin-tiers-title" className="admin-section-title">
                Users by Plan Tier
              </h2>
              <div className="admin-tier-grid">
                {tierCards.map(({ key, label, count }) => {
                  const pct = totalUsers > 0 ? Math.round((count / totalUsers) * 100) : 0;
                  return (
                    <div key={key} className={`admin-tier-card admin-tier-card--${key}`}>
                      <span className="admin-tier-card__label">{label}</span>
                      <strong className="admin-tier-card__value">{count.toLocaleString()}</strong>
                      <small className="admin-tier-card__share">{pct}% of users</small>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="admin-section" aria-labelledby="admin-broadcast-title">
              <div className="admin-section-heading">
                <h2 id="admin-broadcast-title" className="admin-section-title">
                  Broadcast Message
                </h2>
                <span className="admin-audience-count">
                  {targetCount} recipient{targetCount === 1 ? '' : 's'}
                </span>
              </div>

              <form className="admin-broadcast-card" onSubmit={handleBroadcast}>
                <div className="admin-tier-pills" role="group" aria-label="Broadcast audience">
                  {TIER_OPTIONS.map((option) => (
                    <button
                      key={option.id}
                      type="button"
                      className={`admin-tier-pill ${targetTier === option.id ? 'is-selected' : ''}`}
                      onClick={() => setTargetTier(option.id)}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>

                <textarea
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  maxLength={4096}
                  rows={4}
                  aria-label="Broadcast message"
                  placeholder="Write an announcement or update to send via the Telegram bot..."
                  disabled={isSending}
                />

                <div className="admin-broadcast-footer">
                  <span className="admin-char-count">{message.length} / 4096</span>
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={isSending}
                    disabled={!message.trim() || targetCount === 0}
                    leftIcon={<Send size={15} />}
                  >
                    Send Broadcast
                  </Button>
                </div>

                {broadcastResult && (
                  <p
                    className={`admin-broadcast-result is-${broadcastResult.type}`}
                    role={broadcastResult.type === 'error' ? 'alert' : 'status'}
                  >
                    {broadcastResult.text}
                  </p>
                )}
              </form>
            </section>

            {stats.recent_broadcasts.length > 0 && (
              <section className="admin-section" aria-labelledby="admin-history-title">
                <h2 id="admin-history-title" className="admin-section-title">
                  Recent Broadcasts
                </h2>
                <ul className="admin-broadcast-history">
                  {stats.recent_broadcasts.map((item) => (
                    <li key={item.id} className="admin-broadcast-item">
                      <div className="admin-broadcast-item__meta">
                        <span className="admin-broadcast-item__badge">
                          <Activity size={12} /> {item.target_tier === 'all' ? 'All users' : item.target_tier}
                        </span>
                        <time dateTime={item.created_at}>
                          {new Date(item.created_at).toLocaleString(undefined, {
                            dateStyle: 'medium',
                            timeStyle: 'short',
                          })}
                        </time>
                      </div>
                      <p className="admin-broadcast-item__text">{item.message}</p>
                      <div className="admin-broadcast-item__stats">
                        <span>Sent: {item.sent_count} / {item.total_targets}</span>
                        {item.failed_count > 0 && (
                          <span className="is-failed">Failed: {item.failed_count}</span>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        ) : null}
      </div>
    </div>
  );
}

function MetricCard({
  icon,
  label,
  value,
  tone = 'default',
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone?: 'default' | 'success' | 'accent';
}) {
  return (
    <div className={`admin-kpi-card admin-kpi-card--${tone}`}>
      <div className="admin-kpi-card__icon" aria-hidden="true">
        {icon}
      </div>
      <div className="admin-kpi-card__meta">
        <span>{label}</span>
        <strong>{value.toLocaleString()}</strong>
      </div>
    </div>
  );
}
