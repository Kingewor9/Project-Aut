import React, { useEffect, useState } from 'react';
import { ArrowLeft, ArrowUpRight, Check, Crown, LoaderCircle, Sparkles, Zap } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { usePlan } from '@/hooks/usePlan';
import { useAuth } from '@/context/AuthContext';
import { subscriptionsApi } from '@/api/subscriptions';
import { Badge } from '@/components/ui/Badge';
import { hapticImpact, hapticNotification, openExternalLink } from '@/lib/telegram';
import type { Plan, PlanId } from '@/types/subscription';
import './PlansPage.css';

const icons = { free: Zap, starter: Sparkles, pro: Crown, agency: Crown } as const;
const formatNgn = (amount: number) => new Intl.NumberFormat('en-NG', {
  style: 'currency',
  currency: 'NGN',
  maximumFractionDigits: 0,
}).format(amount);

export default function PlansPage() {
  const navigate = useNavigate();
  const { subscription, allPlans, isLoading, error, refetch } = usePlan();
  const { refetch: refetchProfile } = useAuth();
  const [durationDays, setDurationDays] = useState<30 | 90>(30);
  const [busyPlan, setBusyPlan] = useState<PlanId | null>(null);
  const [checkoutError, setCheckoutError] = useState<string | null>(null);

  useEffect(() => {
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        void refetch();
        void refetchProfile();
      }
    };
    document.addEventListener('visibilitychange', onVisibilityChange);
    return () => document.removeEventListener('visibilitychange', onVisibilityChange);
  }, [refetch, refetchProfile]);

  async function beginCheckout(planId: PlanId) {
    if (planId === 'free') return;
    setBusyPlan(planId);
    setCheckoutError(null);
    hapticImpact('medium');
    try {
      const { checkout_url } = await subscriptionsApi.initiatePassPayment(planId, durationDays);
      openExternalLink(checkout_url);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Could not open checkout. Please try again.';
      setCheckoutError(message);
      hapticNotification('error');
    } finally {
      setBusyPlan(null);
    }
  }

  const expiry = subscription?.expires_at ? new Date(subscription.expires_at) : null;
  const daysRemaining = expiry
    ? Math.max(0, Math.ceil((expiry.getTime() - Date.now()) / 86_400_000))
    : null;

  return (
    <main className="plans-page">
      <header className="plans-page__header">
        <button className="plans-page__back" onClick={() => navigate(-1)} aria-label="Back">
          <ArrowLeft size={19} />
        </button>
        <div>
          <p className="plans-page__eyebrow">Automata / Billing</p>
          <h1>Make room to grow.</h1>
        </div>
      </header>
      <p className="plans-page__intro">
        One pass. More channels, sharper content, and a publishing rhythm that keeps going.
      </p>

      {subscription && (
        <section className="active-pass" aria-label="Current plan">
          <div className="active-pass__top">
            <span className="active-pass__marker"><span /> ACTIVE PASS</span>
            <span className="active-pass__index">01 / 01</span>
          </div>
          <div className="active-pass__body">
            <div>
              <p className="active-pass__label">Your plan</p>
              <h2>{subscription.plan_name}</h2>
            </div>
            <div className="active-pass__term">
              {subscription.plan_id === 'free' ? (
                <span>Manual generation</span>
              ) : daysRemaining === null ? (
                <span>Pass active</span>
              ) : (
                <>
                  <strong>{daysRemaining}</strong>
                  <span>{daysRemaining === 1 ? 'day remaining' : 'days remaining'}</span>
                </>
              )}
            </div>
          </div>
          {expiry && subscription.plan_id !== 'free' && (
            <p className="active-pass__expiry">
              Ends {expiry.toLocaleDateString('en-NG', { day: 'numeric', month: 'long', year: 'numeric' })}
            </p>
          )}
          {subscription.plan_id !== 'free' && (
            <button className="active-pass__renew" onClick={() => void beginCheckout(subscription.plan_id)}>
              {busyPlan === subscription.plan_id
                ? <><LoaderCircle size={15} className="plans-spinner" /> Preparing checkout</>
                : <>Renew this pass <ArrowUpRight size={15} /></>}
            </button>
          )}
        </section>
      )}

      <section className="billing-cycle" aria-label="Choose pass duration">
        <div>
          <p className="billing-cycle__eyebrow">Choose your pass</p>
          <h2>How long are we going?</h2>
        </div>
        <div className="billing-cycle__toggle" role="group" aria-label="Pass duration">
          <button
            aria-pressed={durationDays === 30}
            className={durationDays === 30 ? 'is-selected' : ''}
            onClick={() => setDurationDays(30)}
          >
            30 days
          </button>
          <button
            aria-pressed={durationDays === 90}
            className={durationDays === 90 ? 'is-selected' : ''}
            onClick={() => setDurationDays(90)}
          >
            90 days <span>Save up to ₦20k</span>
          </button>
        </div>
      </section>

      {checkoutError && <p className="plans-message plans-message--error" role="alert">{checkoutError}</p>}
      {isLoading ? (
        <div className="plans-page__loading"><LoaderCircle size={18} className="plans-spinner" /> Loading your plans…</div>
      ) : error ? (
        <div className="plans-message" role="alert">
          <span>{error}</span>
          <button onClick={() => void refetch()}>Try again</button>
        </div>
      ) : (
        <div className="plans-page__list stagger">
          {allPlans?.plans.map((plan) => (
            <PlanCard
              key={plan.id}
              plan={plan}
              durationDays={durationDays}
              isBusy={busyPlan === plan.id}
              onChoose={() => void beginCheckout(plan.id)}
            />
          ))}
        </div>
      )}
      <p className="plans-page__note">
        Secure one-time payment in naira. Your pass activates as soon as payment is confirmed.
      </p>
    </main>
  );
}

function PlanCard({
  plan,
  durationDays,
  isBusy,
  onChoose,
}: {
  plan: Plan;
  durationDays: 30 | 90;
  isBusy: boolean;
  onChoose: () => void;
}) {
  const Icon = icons[plan.id];
  const amount = durationDays === 30 ? plan.price_30_days_ngn : plan.price_90_days_ngn;
  const saving = plan.price_30_days_ngn * 3 - plan.price_90_days_ngn;
  const isCurrent = plan.is_current;
  const isFree = plan.id === 'free';

  return (
    <article className={`plan-card plan-card--${plan.id} ${plan.id === 'pro' ? 'plan-card--featured' : ''}`}>
      {plan.id === 'pro' && <span className="plan-card__ribbon">THE CROWD FAVOURITE</span>}
      <div className="plan-card__topline">
        <span className="plan-card__icon"><Icon size={18} /></span>
        {isCurrent && <Badge variant="success">Your plan</Badge>}
      </div>
      <div className="plan-card__title-row">
        <h2>{plan.name}</h2>
        <div className="plan-card__price">
          <strong>{isFree ? 'Free' : formatNgn(amount)}</strong>
          {!isFree && <span>one-time / {durationDays} days</span>}
        </div>
      </div>
      {!isFree && durationDays === 90 && saving > 0 && (
        <p className="plan-card__saving">Save {formatNgn(saving)} over three monthly passes</p>
      )}
      <div className="plan-card__limits">
        <span>{plan.max_channels} {plan.max_channels === 1 ? 'active channel' : 'active channels'}</span>
        <span>{plan.max_post_characters.toLocaleString()} chars / post</span>
        <span>{plan.max_email_characters.toLocaleString()} chars / email</span>
      </div>
      <ul>{plan.features.map((feature) => <li key={feature}><Check size={15} />{feature}</li>)}</ul>
      <button
        className="plan-card__button"
        disabled={isFree || isBusy}
        onClick={onChoose}
      >
        {isBusy
          ? <><LoaderCircle size={16} className="plans-spinner" /> Opening secure checkout</>
          : isFree
            ? 'Included forever'
            : 'Pay with Bank Transfer / Card'}
      </button>
    </article>
  );
}
