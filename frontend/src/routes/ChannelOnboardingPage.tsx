import React from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft, ArrowRight, Check, CheckCircle2, Info, Plus, Send, Sparkles, Trash2,
} from 'lucide-react';
import { channelsApi } from '@/api/channels';
import { subscriptionsApi } from '@/api/subscriptions';
import { usePlan } from '@/hooks/usePlan';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';
import type {
  Channel, ChannelAudience, ChannelRules, ChannelSchedule, CTAConfig,
  ChannelPurpose, EmailSample, ProductOffer, QuizPollExample, WritingDNA,
} from '@/types/channel';
import { hapticImpact, hapticNotification, openInvoice } from '@/lib/telegram';
import './ChannelOnboardingPage.css';

const NICHES = ['Sports', 'Finance', 'Education', 'Relationships', 'Marketing', 'Entertainment', 'Technology', 'Gaming', 'Lifestyle', 'Products / Services'];
const GOALS = ['Grow the channel', 'Increase engagement', 'Get link clicks', 'Get Telegram DMs', 'Generate leads', 'Sell products / services', 'Promote another channel', 'Get subscribers', 'Drive traffic'];
const TONES = ['Casual', 'Professional', 'Friendly', 'Funny', 'Bold', 'Authoritative', 'Motivational', 'Conversational', 'Educational', 'Opinionated'];
const WRITING_STYLES = ['Short and punchy', 'Detailed and educational', 'Storytelling', 'News-style', 'Conversational', 'Opinionated', 'Inspirational'];
const FORMATTING = ['Short paragraphs', 'Headings', 'Bullet points', 'Numbered lists', 'Bold text', 'Quotes', 'Questions', 'Separators'];
const CONTENT_TYPES = ['Educational', 'Tips', 'News / update', 'Story', 'Engagement', 'Question', 'Poll', 'Promotional', 'Announcement'];
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
const POST_LENGTH_OPTIONS = [
  { characters: 750, plan: 'Free & Starter' },
  { characters: 1500, plan: 'Pro' },
  { characters: 2500, plan: 'Agency' },
] as const;

const emptyAudience: ChannelAudience = { interests: [] };
const emptyRules: ChannelRules = { always_do: [], never_do: [], forbidden_topics: [], forbidden_words: [] };
const emptySchedule: ChannelSchedule = { timezone: 'UTC', posts_per_day: 1, posting_times: ['09:00'], active_days: DAYS, daily_times: {} };
const emptyWritingDNA: WritingDNA = { mode: 'manual', content_style: 'text_only', tone: [], personality: [], formatting: [], corrective_prompts: [], sample_posts: [], sample_emails: [], sample_polls: [], style_analysis: {} };

function createEmptyQuizPoll(): QuizPollExample {
  return { question: '', options: ['', ''], correct_option_id: 0 };
}

function toggleValue(values: string[], value: string) {
  return values.includes(value) ? values.filter((item) => item !== value) : [...values, value];
}

function csvToList(value: string) {
  return value.split(',').map((item) => item.trim()).filter(Boolean);
}

function listToCsv(value: string[]) {
  return value.join(', ');
}

export default function ChannelOnboardingPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { subscription, isLoading: isPlanLoading, error: planError } = usePlan();
  const [channel, setChannel] = React.useState<Channel | null>(null);
  const [step, setStep] = React.useState(0);
  const [isLoading, setIsLoading] = React.useState(true);
  const [isSaving, setIsSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [customTopic, setCustomTopic] = React.useState('');
  const [identity, setIdentity] = React.useState({
    channel_purpose: 'telegram_marketing' as ChannelPurpose,
    niches: [] as string[], topics: [] as string[], audience: emptyAudience,
    conversion_goals: [] as string[], rules: emptyRules, frequency: 'daily', schedule: emptySchedule,
  });
  const [brain, setBrain] = React.useState({ writing_dna: emptyWritingDNA, content_types: ['Educational', 'Tips', 'Engagement'] });
  const [cta, setCta] = React.useState({ enabled: false, products: [] as ProductOffer[], ctas: [] as CTAConfig[], promotion_style: 'Soft sell', max_promotions_per_week: 2 });
  const [publishMode, setPublishMode] = React.useState<'approval' | 'auto'>('approval');
  const [testPost, setTestPost] = React.useState('');
  const [testTopic, setTestTopic] = React.useState('');
  const [testContext, setTestContext] = React.useState('');
  const [testType, setTestType] = React.useState('Educational');
  const [remainingTests, setRemainingTests] = React.useState<number | null>(null);
  const [remainingAnalyses, setRemainingAnalyses] = React.useState<number | null>(null);
  const [purchasingCredits, setPurchasingCredits] = React.useState<'test_generation' | 'style_analysis' | null>(null);
  const [isTesting, setIsTesting] = React.useState(false);
  const [feedbackStatus, setFeedbackStatus] = React.useState<string | null>(null);
  const [isSendingFeedback, setIsSendingFeedback] = React.useState(false);
  const [correctivePromptInput, setCorrectivePromptInput] = React.useState('');
  const [isSendingCorrectivePrompt, setIsSendingCorrectivePrompt] = React.useState(false);
  const [removingCorrectiveIndex, setRemovingCorrectiveIndex] = React.useState<number | null>(null);
  const [correctivePromptStatus, setCorrectivePromptStatus] = React.useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [isAnalyzingStyle, setIsAnalyzingStyle] = React.useState(false);
  const [analysisStatus, setAnalysisStatus] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!id) return;
    channelsApi.get(id)
      .then((result) => {
        setChannel(result);
        const savedBrain = result.brain;
        setIdentity({
          channel_purpose: savedBrain.channel_purpose ?? 'telegram_marketing',
          niches: savedBrain.niches ?? (savedBrain.niche ? [savedBrain.niche] : []),
          topics: savedBrain.topics ?? [],
          audience: savedBrain.audience ?? { ...emptyAudience, description: savedBrain.audience_description },
          conversion_goals: savedBrain.conversion_goals ?? (savedBrain.goals ? [savedBrain.goals] : []),
          rules: savedBrain.rules ?? emptyRules,
          frequency: savedBrain.frequency ?? 'daily',
          schedule: result.schedule ?? emptySchedule,
        });
        setBrain({
          writing_dna: {
            ...emptyWritingDNA,
            ...savedBrain.writing_dna,
            corrective_prompts: savedBrain.writing_dna?.corrective_prompts ?? [],
            sample_polls: savedBrain.writing_dna?.sample_polls ?? [],
          },
          content_types: savedBrain.content_types ?? ['Educational', 'Tips', 'Engagement'],
        });
        setCta({ enabled: savedBrain.cta_enabled ?? false, products: savedBrain.products ?? [], ctas: savedBrain.ctas ?? [], promotion_style: savedBrain.promotion_style ?? 'Soft sell', max_promotions_per_week: savedBrain.max_promotions_per_week ?? 2 });
        setPublishMode(result.publish_mode);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load channel'))
      .finally(() => setIsLoading(false));
  }, [id]);

  const updateAudience = (patch: Partial<ChannelAudience>) => setIdentity((current) => ({ ...current, audience: { ...current.audience, ...patch } }));
  const updateRules = (patch: Partial<ChannelRules>) => setIdentity((current) => ({ ...current, rules: { ...current.rules, ...patch } }));
  const updateDNA = (patch: Partial<WritingDNA>) => setBrain((current) => ({ ...current, writing_dna: { ...current.writing_dna, ...patch } }));
  const planCharacterLimit = subscription?.max_post_characters ?? null;
  const planEmailCharacterLimit = subscription?.max_email_characters ?? null;

  React.useEffect(() => {
    if (!channel || planCharacterLimit === null) return;
    setBrain((current) => {
      const savedLimit = current.writing_dna.post_length_characters;
      const selectedLimit = savedLimit ?? 750;
      const availableLimit = [...POST_LENGTH_OPTIONS].reverse().find(
        ({ characters }) => characters <= selectedLimit && characters <= planCharacterLimit,
      )?.characters ?? 750;
      return savedLimit === availableLimit
        ? current
        : { ...current, writing_dna: { ...current.writing_dna, post_length_characters: availableLimit } };
    });
  }, [channel, planCharacterLimit]);

  const saveStep = async (nextStep: number) => {
    if (!id) return;
    setIsSaving(true);
    setError(null);
    try {
      if (step === 0) {
        if (!identity.niches.length || !identity.topics.length || !identity.audience.description?.trim()) {
          setError('Choose at least one niche and topic, then describe your audience.');
          return;
        }
        const updated = await channelsApi.saveIdentity(id, identity);
        setChannel(updated);
      } else if (step === 1) {
        const writingDNA = brain.writing_dna;
        const sampleCount = writingDNA.sample_posts.filter((sample) => sample.trim()).length;
        if (writingDNA.mode === 'samples') {
          if (identity.channel_purpose === 'email_marketing') {
            const completeEmails = (writingDNA.sample_emails ?? []).filter((sample) =>
              sample.subject.trim() && sample.preview_text.trim() && sample.body.trim()
            );
            if (completeEmails.length < 3 || !['analyzed', 'approved'].includes(writingDNA.style_analysis_status ?? '')) {
              setError('Add and analyze at least 3 complete email samples, including a subject, preview text, and email body.');
              return;
            }
          } else if (writingDNA.content_style === 'quiz_polls') {
            const completePolls = (writingDNA.sample_polls ?? []).filter((poll) =>
              poll.question.trim()
              && poll.options.length >= 2
              && poll.options.every((option) => option.trim())
              && poll.correct_option_id >= 0
              && poll.correct_option_id < poll.options.length
            );
            if (completePolls.length < 3) {
              setError('Complete at least 3 quiz polls, including each question, its options, and the correct answer.');
              return;
            }
          } else if (sampleCount < 3 || !['analyzed', 'approved'].includes(writingDNA.style_analysis_status ?? '')) {
            setError('Analyze at least 3 real posts and review the voice profile before continuing.');
            return;
          }
        }
        if (writingDNA.mode === 'manual' && !writingDNA.tone.length) {
          setError('Choose a tone or add writing samples so your AI has a clear voice.');
          return;
        }
        const approvedDNA = writingDNA.style_analysis_status === 'analyzed'
          ? { ...writingDNA, style_analysis_status: 'approved' as const }
          : writingDNA;
        const updated = await channelsApi.saveBrain(id, { ...brain, writing_dna: approvedDNA });
        setBrain((current) => ({ ...current, writing_dna: approvedDNA }));
        setChannel(updated);
      } else if (step === 2) {
        const updated = await channelsApi.saveCta(id, cta);
        setChannel(updated);
      }
      setStep(nextStep);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save this step');
    } finally {
      setIsSaving(false);
    }
  };

  const activate = async () => {
    if (!id) return;
    setIsSaving(true);
    setError(null);
    try {
      const updated = await channelsApi.activate(id, publishMode);
      setChannel(updated);
      hapticNotification('success');
      navigate(`/channels/${id}`, { replace: true });
    } catch (err) {
      hapticNotification('error');
      setError(err instanceof Error ? err.message : 'Could not activate AI');
    } finally {
      setIsSaving(false);
    }
  };

  const generateTest = async () => {
    if (!id || !testTopic.trim()) return;
    setIsTesting(true);
    setError(null);
    try {
      const result = await channelsApi.testGeneration(id, { content_type: testType, topic: testTopic.trim(), context: testContext.trim() || undefined });
      setTestPost(result.content);
      setRemainingTests(result.remaining_tests);
    } catch (err) {
      if (err instanceof Error && /allowance|test posts/i.test(err.message)) setRemainingTests(0);
      setError(err instanceof Error ? err.message : 'Could not generate a test post');
    } finally {
      setIsTesting(false);
    }
  };

  const sendFeedback = async (feedback: string) => {
    if (!id) return;
    setIsSendingFeedback(true);
    setFeedbackStatus(null);
    try {
      await channelsApi.testGenerationFeedback(id, feedback);
      setFeedbackStatus('Feedback saved');
    } catch {
      setFeedbackStatus('Could not save feedback');
    } finally {
      setIsSendingFeedback(false);
    }
  };

  const sendCorrectivePrompt = async () => {
    const prompt = correctivePromptInput.trim();
    if (!id || !prompt || isSendingCorrectivePrompt) return;
    setIsSendingCorrectivePrompt(true);
    setCorrectivePromptStatus(null);
    try {
      const updated = await channelsApi.addCorrectivePrompt(id, prompt);
      setChannel(updated);
      setBrain((current) => ({
        ...current,
        writing_dna: {
          ...current.writing_dna,
          corrective_prompts: updated.brain.writing_dna?.corrective_prompts ?? [],
        },
      }));
      setCorrectivePromptInput('');
      setCorrectivePromptStatus({
        type: 'success',
        message: 'Saved — the AI will write like this from the next post onward.',
      });
      hapticNotification('success');
    } catch (err) {
      hapticNotification('error');
      setCorrectivePromptStatus({
        type: 'error',
        message: err instanceof Error ? err.message : 'Could not send corrective instruction',
      });
    } finally {
      setIsSendingCorrectivePrompt(false);
    }
  };

  const removeCorrectivePrompt = async (index: number) => {
    if (!id || removingCorrectiveIndex !== null) return;
    setRemovingCorrectiveIndex(index);
    setCorrectivePromptStatus(null);
    try {
      const updated = await channelsApi.removeCorrectivePrompt(id, index);
      setChannel(updated);
      setBrain((current) => ({
        ...current,
        writing_dna: {
          ...current.writing_dna,
          corrective_prompts: updated.brain.writing_dna?.corrective_prompts ?? [],
        },
      }));
      hapticImpact('light');
    } catch (err) {
      setCorrectivePromptStatus({
        type: 'error',
        message: err instanceof Error ? err.message : 'Could not remove corrective instruction',
      });
    } finally {
      setRemovingCorrectiveIndex(null);
    }
  };

  const analyzeStyle = async () => {
    if (!id || (identity.channel_purpose !== 'email_marketing' && brain.writing_dna.content_style === 'quiz_polls')) return;
    const samples = brain.writing_dna.sample_posts.filter((sample) => sample.trim());
    const emailSamples = (brain.writing_dna.sample_emails ?? []).filter((sample) =>
      sample.subject.trim() && sample.preview_text.trim() && sample.body.trim()
    );
    if ((identity.channel_purpose === 'email_marketing' ? emailSamples.length : samples.length) < 3) {
      setError(identity.channel_purpose === 'email_marketing'
        ? 'Add at least 3 complete email samples before analyzing your writing style.'
        : 'Add at least 3 real posts before analyzing your writing style.');
      return;
    }
    setIsAnalyzingStyle(true);
    setAnalysisStatus(null);
    setError(null);
    try {
      const analyzedDNA = await channelsApi.analyzeStyle(id, identity.channel_purpose === 'email_marketing'
        ? { sample_emails: emailSamples }
        : { sample_posts: samples });
      setBrain((current) => ({
        ...current,
        writing_dna: {
          ...analyzedDNA,
          sample_posts: samples,
          sample_emails: emailSamples,
          corrective_prompts: current.writing_dna.corrective_prompts ?? [],
          post_length_characters: current.writing_dna.post_length_characters,
        },
      }));
      setRemainingAnalyses(analyzedDNA.remaining_analyses);
      setAnalysisStatus('Analysis ready. Review and edit the profile below.');
    } catch (err) {
      if (err instanceof Error && err.message.toLowerCase().includes('allowance')) setRemainingAnalyses(0);
      setError(err instanceof Error ? err.message : 'Could not analyze your posts');
    } finally {
      setIsAnalyzingStyle(false);
    }
  };

  const purchaseCredits = async (usageType: 'test_generation' | 'style_analysis') => {
    if (!id) return;
    setPurchasingCredits(usageType);
    setError(null);
    try {
      const invoice = await subscriptionsApi.createUsageCreditInvoice(id, usageType);
      openInvoice(invoice.invoice_link, (status) => {
        if (status === 'paid') {
          if (usageType === 'test_generation') setRemainingTests(5);
          else setRemainingAnalyses(5);
          hapticNotification('success');
        } else if (status === 'failed') {
          setError('The payment could not be completed.');
          hapticNotification('error');
        }
        setPurchasingCredits(null);
      });
    } catch (err) {
      setPurchasingCredits(null);
      setError(err instanceof Error ? err.message : 'Could not open the payment');
    }
  };

  if (isLoading) return <div className="onboarding-page onboarding-page--loading">Loading your channel...</div>;
  if (!channel) return <div className="onboarding-page"><div className="onboarding-error">{error ?? 'Channel not found'}</div></div>;

  return (
    <div className="onboarding-page">
      <header className="onboarding-header">
        <button className="onboarding-back" onClick={() => { hapticImpact('light'); navigate(-1); }} aria-label="Go back"><ArrowLeft size={20} /></button>
        <div className="onboarding-header__identity"><Avatar src={channel.photo_url} name={channel.name} size={34} /><span>{channel.name}</span></div>
        <span className="onboarding-header__count">{step + 1} / 4</span>
      </header>

      <div className="onboarding-progress" aria-label="Onboarding progress">
        {['Channel Identity', 'Channel Brain', 'CTA Library', 'Setup & Activate'].map((label, index) => (
          <button key={label} className={`onboarding-progress__item ${index === step ? 'is-current' : ''} ${index < step ? 'is-complete' : ''}`} onClick={() => (channel.is_active || index < step) && setStep(index)} disabled={!channel.is_active && index > step}>
            <span>{index < step ? <Check size={14} /> : index + 1}</span><small>{label}</small>
          </button>
        ))}
      </div>

      <main className="onboarding-body">
        {step === 0 && <IdentityStep channel={channel} identity={identity} updateAudience={updateAudience} updateRules={updateRules} setIdentity={setIdentity} customTopic={customTopic} setCustomTopic={setCustomTopic} canSchedule={!isPlanLoading && subscription?.plan_id !== 'free' && !planError} planLoading={isPlanLoading} />}
        {step === 1 && <BrainStepWithAnalysis brain={brain} channelPurpose={identity.channel_purpose} updateDNA={updateDNA} setBrain={setBrain} analyzeStyle={analyzeStyle} isAnalyzingStyle={isAnalyzingStyle} analysisStatus={analysisStatus} remainingAnalyses={remainingAnalyses} purchaseCredits={purchaseCredits} purchasingCredits={purchasingCredits} planCharacterLimit={planCharacterLimit} planEmailCharacterLimit={planEmailCharacterLimit} emailAllowance={subscription?.emails_per_channel ?? null} isPlanLoading={isPlanLoading} planError={planError} planName={subscription?.plan_name ?? null} />}
        {step === 2 && <CtaStep cta={cta} setCta={setCta} />}
        {step === 3 && <ActivateStep channel={channel} identity={identity} brain={brain} cta={cta} publishMode={publishMode} setPublishMode={setPublishMode} testPost={testPost} testTopic={testTopic} setTestTopic={setTestTopic} testContext={testContext} setTestContext={setTestContext} testType={testType} setTestType={setTestType} remainingTests={remainingTests} isTesting={isTesting} generateTest={generateTest} sendFeedback={sendFeedback} feedbackStatus={feedbackStatus} isSendingFeedback={isSendingFeedback} correctivePromptInput={correctivePromptInput} setCorrectivePromptInput={setCorrectivePromptInput} sendCorrectivePrompt={sendCorrectivePrompt} removeCorrectivePrompt={removeCorrectivePrompt} isSendingCorrectivePrompt={isSendingCorrectivePrompt} removingCorrectiveIndex={removingCorrectiveIndex} correctivePromptStatus={correctivePromptStatus} purchaseCredits={purchaseCredits} purchasingCredits={purchasingCredits} canSchedule={!isPlanLoading && subscription?.plan_id !== 'free' && !planError} canAutoPublish={subscription?.plan_id === 'starter' || subscription?.plan_id === 'agency'} isFreePlan={!subscription || subscription.plan_id === 'free'} />}

        {error && <div className="onboarding-error"><Info size={17} />{error}</div>}
        <div className="onboarding-actions">
          {step > 0 && <Button variant="ghost" onClick={() => setStep(step - 1)} leftIcon={<ArrowLeft size={17} />}>Back</Button>}
          {step < 3 ? <Button variant="primary" isLoading={isSaving} onClick={() => void saveStep(step + 1)} rightIcon={<ArrowRight size={17} />}>{step === 2 && !cta.enabled ? 'Skip for now' : 'Save & continue'}</Button> : <Button variant="primary" isLoading={isSaving} onClick={() => void activate()} leftIcon={<Sparkles size={17} />}>Activate AI</Button>}
        </div>
      </main>
    </div>
  );
}

type IdentityProps = { channel: Channel; identity: { channel_purpose: ChannelPurpose; niches: string[]; topics: string[]; audience: ChannelAudience; conversion_goals: string[]; rules: ChannelRules; frequency: string; schedule: ChannelSchedule }; updateAudience: (patch: Partial<ChannelAudience>) => void; updateRules: (patch: Partial<ChannelRules>) => void; setIdentity: React.Dispatch<React.SetStateAction<IdentityProps['identity']>>; customTopic: string; setCustomTopic: React.Dispatch<React.SetStateAction<string>>; canSchedule: boolean; planLoading: boolean };
function IdentityStep({ channel, identity, updateAudience, updateRules, setIdentity, customTopic, setCustomTopic, canSchedule, planLoading }: IdentityProps) {
  const navigate = useNavigate();
  const addTopic = () => { if (customTopic.trim()) { setIdentity((current) => ({ ...current, topics: [...new Set([...current.topics, customTopic.trim()])] })); setCustomTopic(''); } };
  return <section className="onboarding-section">
    <div className="section-intro"><span className="eyebrow">Part A</span><h1>Teach your AI what this channel is about</h1><p>Set the audience, content boundaries, goals, and schedule your AI manager should follow.</p></div>
    <div className="channel-confirmation"><Avatar src={channel.photo_url} name={channel.name} size={56} /><div><strong>{channel.name}</strong><span>{channel.username ? `@${channel.username}` : channel.telegram_channel_id}</span></div><CheckCircle2 size={19} /></div>
    <FieldGroup title="Channel Purpose" hint="Choose the kind of marketing content your AI should create."><div className="chip-grid">{([['telegram_marketing', 'Telegram Marketing'], ['whatsapp_marketing', 'WhatsApp Marketing'], ['email_marketing', 'Email Marketing']] as const).map(([value, label]) => <Chip key={value} label={label} selected={identity.channel_purpose === value} onClick={() => setIdentity((current) => ({ ...current, channel_purpose: value }))} />)}</div></FieldGroup>
    <FieldGroup title="What is your channel about?" hint="Choose one or more niches."><div className="chip-grid">{NICHES.map((item) => <Chip key={item} label={item} selected={identity.niches.includes(item)} onClick={() => setIdentity((current) => ({ ...current, niches: toggleValue(current.niches, item) }))} />)}</div></FieldGroup>
    <FieldGroup title="What should your AI regularly create content about?" hint="Add focused topics so your content stays useful."><div className="chip-grid">{identity.niches.flatMap((niche) => ({ Marketing: ['Facebook Ads', 'Sales', 'Lead Generation', 'Copywriting'], Sports: ['News', 'Analysis', 'Tips'], Finance: ['Investing', 'Money habits', 'Business'], Education: ['How-to guides', 'Study tips'] }[niche] ?? [])).map((item) => <Chip key={item} label={item} selected={identity.topics.includes(item)} onClick={() => setIdentity((current) => ({ ...current, topics: toggleValue(current.topics, item) }))} />)}</div><div className="inline-input"><input value={customTopic} onChange={(event) => setCustomTopic(event.target.value)} onKeyDown={(event) => event.key === 'Enter' && (event.preventDefault(), addTopic())} placeholder="Add a custom topic" /><button type="button" onClick={addTopic} aria-label="Add topic"><Plus size={18} /></button></div><div className="selected-list">{identity.topics.map((topic) => <span key={topic}>{topic}<button type="button" onClick={() => setIdentity((current) => ({ ...current, topics: current.topics.filter((item) => item !== topic) }))}>×</button></span>)}</div></FieldGroup>
    <FieldGroup title="Who is this content for?" hint="A specific audience helps the AI choose the right examples and language."><div className="form-grid"><label>Age range<input value={identity.audience.age_range ?? ''} onChange={(e) => updateAudience({ age_range: e.target.value })} placeholder="18–35" /></label><label>Location<input value={identity.audience.location ?? ''} onChange={(e) => updateAudience({ location: e.target.value })} placeholder="Nigeria, global" /></label><label>Experience level<select value={identity.audience.experience_level ?? ''} onChange={(e) => updateAudience({ experience_level: e.target.value })}><option value="">Select one</option><option>Beginner</option><option>Intermediate</option><option>Advanced</option></select></label><label>Interests<input value={listToCsv(identity.audience.interests)} onChange={(e) => updateAudience({ interests: csvToList(e.target.value) })} placeholder="Business, growth, technology" /></label></div><label>Describe your ideal audience<textarea value={identity.audience.description ?? ''} onChange={(e) => updateAudience({ description: e.target.value })} placeholder="Young Nigerian entrepreneurs who want practical ways to grow their businesses." /></label></FieldGroup>
    <FieldGroup title="What should your content help achieve?"><div className="chip-grid">{GOALS.map((item) => <Chip key={item} label={item} selected={identity.conversion_goals.includes(item)} onClick={() => setIdentity((current) => ({ ...current, conversion_goals: toggleValue(current.conversion_goals, item) }))} />)}</div></FieldGroup>
    <FieldGroup title="Rules & restrictions" hint="These are high-priority instructions for every generated post."><label>Always do<textarea value={identity.rules.always_do.join('\n')} onChange={(e) => updateRules({ always_do: e.target.value.split('\n').filter(Boolean) })} placeholder="Use Nigerian English\nKeep paragraphs short" /></label><label>Never do<textarea value={identity.rules.never_do.join('\n')} onChange={(e) => updateRules({ never_do: e.target.value.split('\n').filter(Boolean) })} placeholder="Do not use profanity\nDo not make financial promises" /></label><label>Custom rules<textarea value={identity.rules.custom_rules ?? ''} onChange={(e) => updateRules({ custom_rules: e.target.value })} placeholder="Any other important guardrails" /></label></FieldGroup>
    <FieldGroup title="When should your AI post?" hint="Daily scheduling is available on paid passes.">
      {canSchedule
        ? <><div className="form-grid"><label>Posts per day<input type="number" min="1" max="10" value={identity.schedule.posts_per_day} onChange={(e) => setIdentity((current) => ({ ...current, schedule: { ...current.schedule, posts_per_day: Number(e.target.value) } }))} /></label><label>Timezone<input value={identity.schedule.timezone} onChange={(e) => setIdentity((current) => ({ ...current, schedule: { ...current.schedule, timezone: e.target.value } }))} placeholder="Africa/Lagos" /></label><label>Posting times<input value={identity.schedule.posting_times.join(', ')} onChange={(e) => setIdentity((current) => ({ ...current, schedule: { ...current.schedule, posting_times: csvToList(e.target.value) } }))} placeholder="08:00, 13:00, 19:00" /></label></div><div className="day-row">{DAYS.map((day) => <Chip key={day} label={day.toUpperCase()} selected={identity.schedule.active_days.includes(day)} onClick={() => setIdentity((current) => ({ ...current, schedule: { ...current.schedule, active_days: toggleValue(current.schedule.active_days, day) } }))} />)}</div></>
        : <div className="plan-limit-notice">{planLoading ? 'Checking your plan access…' : 'Free includes manual generation only. Upgrade to a paid pass to schedule posts.'}<button type="button" onClick={() => navigate('/settings/plans')}>View plans</button></div>}
    </FieldGroup>
  </section>;
}

function BrainStepWithAnalysis({ brain, channelPurpose, updateDNA, setBrain, analyzeStyle, isAnalyzingStyle, analysisStatus, remainingAnalyses, purchaseCredits, purchasingCredits, planCharacterLimit, planEmailCharacterLimit, emailAllowance, isPlanLoading, planError, planName }: { brain: { writing_dna: WritingDNA; content_types: string[] }; channelPurpose: ChannelPurpose; updateDNA: (patch: Partial<WritingDNA>) => void; setBrain: React.Dispatch<React.SetStateAction<{ writing_dna: WritingDNA; content_types: string[] }>>; analyzeStyle: () => Promise<void>; isAnalyzingStyle: boolean; analysisStatus: string | null; remainingAnalyses: number | null; purchaseCredits: (usageType: 'test_generation' | 'style_analysis') => Promise<void>; purchasingCredits: 'test_generation' | 'style_analysis' | null; planCharacterLimit: number | null; planEmailCharacterLimit: number | null; emailAllowance: number | null; isPlanLoading: boolean; planError: string | null; planName: string | null }) {
  const dna = brain.writing_dna;
  return <>
    <BrainStep brain={brain} channelPurpose={channelPurpose} updateDNA={updateDNA} setBrain={setBrain} planCharacterLimit={planCharacterLimit} planEmailCharacterLimit={planEmailCharacterLimit} emailAllowance={emailAllowance} isPlanLoading={isPlanLoading} planError={planError} planName={planName} />
    {dna.mode === 'samples' && (channelPurpose === 'email_marketing' || dna.content_style !== 'quiz_polls') && <section className="style-analysis-panel">
      <div className="style-analysis-panel__heading"><div><span className="eyebrow">Voice profile</span><h2>{channelPurpose === 'email_marketing' ? 'Analyze my emails' : 'Analyze my posts'}</h2><p>We will turn the patterns in your examples into direct writing instructions. You can edit every result before saving.</p></div><Sparkles size={22} /></div>
      <div className="credit-actions">
        <Button variant="secondary" isLoading={isAnalyzingStyle} onClick={() => void analyzeStyle()} disabled={remainingAnalyses === 0} leftIcon={<Sparkles size={16} />}>{channelPurpose === 'email_marketing' ? 'Analyze my emails' : 'Analyze my posts'}</Button>
        {remainingAnalyses === 0 && <Button variant="primary" isLoading={purchasingCredits === 'style_analysis'} onClick={() => void purchaseCredits('style_analysis')}>Get 5 more for 150 Stars</Button>}
      </div>
      {remainingAnalyses !== null && <div className="credit-balance">{remainingAnalyses} analysis credit{remainingAnalyses === 1 ? '' : 's'} remaining</div>}
      {analysisStatus && <div className="analysis-status" role="status"><CheckCircle2 size={16} />{analysisStatus}</div>}
      {['analyzed', 'approved'].includes(dna.style_analysis_status ?? '') && <div className="analysis-fields">
        <label>Overall voice<textarea value={String(dna.style_analysis.overall_voice ?? '')} onChange={(e) => updateDNA({ style_analysis: { ...dna.style_analysis, overall_voice: e.target.value } })} /></label>
        <label>Vocabulary and language<textarea value={dna.vocabulary ?? ''} onChange={(e) => updateDNA({ vocabulary: e.target.value })} /></label>
        <label>Sentence rhythm<textarea value={dna.sentence_style ?? ''} onChange={(e) => updateDNA({ sentence_style: e.target.value })} /></label>
        <label>Paragraph spacing<textarea value={dna.paragraph_structure ?? ''} onChange={(e) => updateDNA({ paragraph_structure: e.target.value })} /></label>
        <label>Hooks and storytelling<textarea value={`${dna.hook_style ?? ''}${dna.style_analysis.storytelling_pattern ? `\n${String(dna.style_analysis.storytelling_pattern)}` : ''}`} onChange={(e) => updateDNA({ hook_style: e.target.value })} /></label>
        <label>Emoji and formatting<textarea value={`${dna.emoji_usage ?? ''}${dna.style_analysis.line_break_pattern ? `\n${String(dna.style_analysis.line_break_pattern)}` : ''}`} onChange={(e) => updateDNA({ emoji_usage: e.target.value })} /></label>
        <label>CTA style<textarea value={dna.cta_style ?? ''} onChange={(e) => updateDNA({ cta_style: e.target.value })} /></label>
        <label>Extra writing instructions<textarea value={dna.advanced_instructions ?? ''} onChange={(e) => updateDNA({ advanced_instructions: e.target.value })} /></label>
      </div>}
    </section>}
  </>;
}

function BrainStep({ brain, channelPurpose, updateDNA, setBrain, planCharacterLimit, planEmailCharacterLimit, emailAllowance, isPlanLoading, planError, planName }: { brain: { writing_dna: WritingDNA; content_types: string[] }; channelPurpose: ChannelPurpose; updateDNA: (patch: Partial<WritingDNA>) => void; setBrain: React.Dispatch<React.SetStateAction<{ writing_dna: WritingDNA; content_types: string[] }>>; planCharacterLimit: number | null; planEmailCharacterLimit: number | null; emailAllowance: number | null; isPlanLoading: boolean; planError: string | null; planName: string | null }) {
  const dna = brain.writing_dna;
  const selectPostLength = (value: string) => {
    const selectedOption = POST_LENGTH_OPTIONS.find(({ characters }) => characters === Number(value));
    if (selectedOption && planCharacterLimit !== null && selectedOption.characters <= planCharacterLimit) {
      updateDNA({ post_length_characters: selectedOption.characters });
    }
  };
  const updatePoll = (pollIndex: number, update: (poll: QuizPollExample) => QuizPollExample) => {
    setBrain((current) => ({
      ...current,
      writing_dna: {
        ...current.writing_dna,
        sample_polls: (current.writing_dna.sample_polls ?? []).map((poll, index) =>
          index === pollIndex ? update(poll) : poll
        ),
      },
    }));
  };

  const pollSamples = dna.sample_polls ?? [];
  const emailSamples = dna.sample_emails ?? [];
  const updateEmailSample = (sampleIndex: number, patch: Partial<EmailSample>) => {
    const samples = [...emailSamples];
    while (samples.length <= sampleIndex) samples.push({ subject: '', preview_text: '', body: '' });
    samples[sampleIndex] = { ...samples[sampleIndex], ...patch };
    updateDNA({ sample_emails: samples });
  };
  const addPoll = () => updateDNA({ sample_polls: [...pollSamples, createEmptyQuizPoll()] });
  const removePoll = (pollIndex: number) => updateDNA({
    sample_polls: pollSamples.filter((_, index) => index !== pollIndex),
  });

  return <section className="onboarding-section">
    <div className="section-intro">
      <span className="eyebrow">Part B</span>
      <h1>Teach your AI how to sound</h1>
      <p>Build a writing style manually, or teach it from examples of the content you publish.</p>
    </div>
    <div className="mode-switch">
      <button type="button" className={dna.mode === 'manual' ? 'is-selected' : ''} onClick={() => updateDNA({ mode: 'manual' })}>Build manually</button>
      <button type="button" className={dna.mode === 'samples' ? 'is-selected' : ''} onClick={() => updateDNA({ mode: 'samples' })}>Learn from my content</button>
    </div>
    {dna.mode === 'manual' ? <>
      <FieldGroup title="Tone and personality">
        <div className="chip-grid">{TONES.map((item) => <Chip key={item} label={item} selected={dna.tone.includes(item)} onClick={() => updateDNA({ tone: toggleValue(dna.tone, item) })} />)}</div>
      </FieldGroup>
      <FieldGroup title="Writing style">
        <div className="chip-grid">{WRITING_STYLES.map((item) => <Chip key={item} label={item} selected={dna.personality.includes(item)} onClick={() => updateDNA({ personality: toggleValue(dna.personality, item) })} />)}</div>
      </FieldGroup>
    </> : <>
      {channelPurpose !== 'email_marketing' && <FieldGroup title="Select content style" hint="Choose the kind of examples you want Automata to learn from.">
        <select
          aria-label="Training content style"
          value={dna.content_style ?? 'text_only'}
          onChange={(event) => {
            const contentStyle = event.target.value as WritingDNA['content_style'];
            updateDNA({
              content_style: contentStyle,
              style_analysis_status: undefined,
              ...(contentStyle === 'quiz_polls' && pollSamples.length === 0
                ? { sample_polls: [createEmptyQuizPoll(), createEmptyQuizPoll(), createEmptyQuizPoll()] }
                : {}),
            });
          }}
        >
          <option value="text_only">Text only</option>
          <option value="quiz_polls">Quiz polls</option>
        </select>
      </FieldGroup>}
      {channelPurpose === 'email_marketing' ? (
        <FieldGroup title="Show us how you write emails" hint="Add 3–5 real campaigns. Every example needs a subject, preview text, and email body.">
          <div className="sample-list">{[0, 1, 2, 3, 4].map((index) => {
            const sample = emailSamples[index] ?? { subject: '', preview_text: '', body: '' };
            return <article className="quiz-poll-card" key={index}>
              <strong>Email example {index + 1}{index > 2 ? ' (optional)' : ''}</strong>
              <label>Subject<input value={sample.subject} onChange={(event) => updateEmailSample(index, { subject: event.target.value })} placeholder="A subject line from your campaign" /></label>
              <label>Preview text<input value={sample.preview_text} onChange={(event) => updateEmailSample(index, { preview_text: event.target.value })} placeholder="The inbox preview text" /></label>
              <label>Email body<textarea value={sample.body} onChange={(event) => updateEmailSample(index, { body: event.target.value })} placeholder="Paste the full email body" /></label>
            </article>;
          })}</div>
        </FieldGroup>
      ) : dna.content_style === 'quiz_polls' ? (
        <FieldGroup title="Quiz poll examples" hint="Add at least 3 examples. Choose the correct answer for each one.">
          <div className="quiz-poll-list">
            {pollSamples.map((poll, pollIndex) => (
              <article className="quiz-poll-card" key={pollIndex}>
                <div className="quiz-poll-card__heading">
                  <strong>Quiz poll {pollIndex + 1}</strong>
                  {pollSamples.length > 3 && (
                    <button type="button" aria-label={`Remove quiz poll ${pollIndex + 1}`} onClick={() => removePoll(pollIndex)}>
                      <Trash2 size={15} />
                    </button>
                  )}
                </div>
                <label>
                  Question
                  <textarea
                    value={poll.question}
                    onChange={(event) => updatePoll(pollIndex, (current) => ({ ...current, question: event.target.value }))}
                    placeholder="Write your quiz question"
                  />
                </label>
                <fieldset className="quiz-poll-options">
                  <legend>Answer options — select the correct answer</legend>
                  {poll.options.map((option, optionIndex) => (
                    <div className="quiz-poll-option" key={optionIndex}>
                      <label>
                        <input
                          type="radio"
                          name={`quiz-poll-${pollIndex}-correct`}
                          checked={poll.correct_option_id === optionIndex}
                          onChange={() => updatePoll(pollIndex, (current) => ({ ...current, correct_option_id: optionIndex }))}
                        />
                        <span>Correct</span>
                      </label>
                      <input
                        value={option}
                        aria-label={`Quiz poll ${pollIndex + 1} option ${optionIndex + 1}`}
                        onChange={(event) => updatePoll(pollIndex, (current) => ({
                          ...current,
                          options: current.options.map((item, index) => index === optionIndex ? event.target.value : item),
                        }))}
                        placeholder={`Option ${optionIndex + 1}`}
                      />
                      {poll.options.length > 2 && (
                        <button
                          type="button"
                          aria-label={`Remove option ${optionIndex + 1} from quiz poll ${pollIndex + 1}`}
                          onClick={() => updatePoll(pollIndex, (current) => ({
                            ...current,
                            options: current.options.filter((_, index) => index !== optionIndex),
                            correct_option_id: current.correct_option_id === optionIndex
                              ? 0
                              : current.correct_option_id > optionIndex
                                ? current.correct_option_id - 1
                                : current.correct_option_id,
                          }))}
                        >
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  ))}
                  <button
                    className="quiz-poll-add-option"
                    type="button"
                    disabled={poll.options.length >= 10}
                    onClick={() => updatePoll(pollIndex, (current) => ({ ...current, options: [...current.options, ''] }))}
                  >
                    <Plus size={14} /> Add answer option
                  </button>
                </fieldset>
              </article>
            ))}
          </div>
          {pollSamples.length < 5 && (
            <button className="quiz-poll-add" type="button" onClick={addPoll}>
              <Plus size={16} /> Add quiz poll
            </button>
          )}
        </FieldGroup>
      ) : (
        <FieldGroup title="Show us how you write" hint="Paste 3–5 real posts. The analysis will become editable Writing DNA.">
          <div className="sample-list">{[0, 1, 2, 3, 4].map((index) => <textarea key={index} value={dna.sample_posts[index] ?? ''} onChange={(event) => { const samples = [...dna.sample_posts]; samples[index] = event.target.value; updateDNA({ sample_posts: samples }); }} placeholder={`Post example ${index + 1}${index > 2 ? ' (optional)' : ''}`} />)}</div>
        </FieldGroup>
      )}
    </>}
    <FieldGroup title="Formatting and feel">
      <div className="chip-grid">{FORMATTING.map((item) => <Chip key={item} label={item} selected={dna.formatting.includes(item)} onClick={() => updateDNA({ formatting: toggleValue(dna.formatting, item) })} />)}</div>
      <div className="form-grid">
        <label>Emoji usage<select value={dna.emoji_usage ?? ''} onChange={(event) => updateDNA({ emoji_usage: event.target.value })}><option value="">Choose</option><option>None</option><option>Minimal</option><option>Moderate</option><option>Heavy</option></select></label>
        {channelPurpose === 'email_marketing' ? <div className="email-limit"><span>Maximum email length</span><strong>{isPlanLoading ? 'Loading…' : planEmailCharacterLimit === null ? 'Unavailable' : `${planEmailCharacterLimit.toLocaleString()} characters`}</strong></div> : <label>Maximum post length<select
          aria-label="Maximum post length"
          value={dna.post_length_characters ?? 750}
          disabled={isPlanLoading || planCharacterLimit === null}
          onChange={(event) => selectPostLength(event.target.value)}
        >
          {POST_LENGTH_OPTIONS.map(({ characters, plan }) => (
            <option key={characters} value={characters} disabled={planCharacterLimit === null || characters > planCharacterLimit}>
              {characters.toLocaleString()} characters{characters > 750 ? ` — ${plan} plan` : ''}
            </option>
          ))}
        </select></label>}
      </div>
      <p className="field-group__hint" role={planError ? 'alert' : undefined}>
        {channelPurpose === 'email_marketing'
          ? isPlanLoading ? 'Loading your plan access…' : planError ? `Could not load plan access: ${planError}` : planEmailCharacterLimit === null || emailAllowance === null ? 'Email plan access is unavailable.' : `${planName} plan: up to ${planEmailCharacterLimit.toLocaleString()} characters and ${emailAllowance} emails per month.`
          : isPlanLoading ? 'Loading your plan access…' : planError ? `Could not load plan access: ${planError}` : planCharacterLimit === null ? 'Plan access is unavailable.' : `${planName} plan: posts are capped at ${planCharacterLimit.toLocaleString()} characters.`}
      </p>
    </FieldGroup>
    <FieldGroup title="Content types">
      <div className="chip-grid">{CONTENT_TYPES.map((item) => <Chip key={item} label={item} selected={brain.content_types.includes(item)} onClick={() => setBrain((current) => ({ ...current, content_types: toggleValue(current.content_types, item) }))} />)}</div>
    </FieldGroup>
    <FieldGroup title="Advanced instructions (optional)">
      <textarea value={dna.advanced_instructions ?? ''} onChange={(event) => updateDNA({ advanced_instructions: event.target.value })} placeholder="Any extra guidance for how your AI should write." />
    </FieldGroup>
  </section>;
}

function CtaStep({ cta, setCta }: { cta: { enabled: boolean; products: ProductOffer[]; ctas: CTAConfig[]; promotion_style: string; max_promotions_per_week: number }; setCta: React.Dispatch<React.SetStateAction<{ enabled: boolean; products: ProductOffer[]; ctas: CTAConfig[]; promotion_style: string; max_promotions_per_week: number }>> }) {
  const product = cta.products[0] ?? { name: '', description: '', selling_points: [], benefits: [] };
  const updateProduct = (patch: Partial<ProductOffer>) => setCta((current) => ({ ...current, products: [{ ...product, ...patch }] }));
  const ctaConfig = cta.ctas[0] ?? { type: 'Telegram DM' };
  const updateCta = (patch: Partial<CTAConfig>) => setCta((current) => ({ ...current, ctas: [{ ...ctaConfig, ...patch }] }));
  return <section className="onboarding-section"><div className="section-intro"><span className="eyebrow">Part C</span><h1>Give your AI a CTA library</h1><p>Optional. Add products and destinations only when promotion is part of your strategy. Your AI will not attach a CTA to every post.</p></div><div className="toggle-row"><div><strong>Use products and CTAs</strong><span>Enable this when you sell, promote, or drive traffic.</span></div><button className={`toggle ${cta.enabled ? 'is-on' : ''}`} onClick={() => setCta((current) => ({ ...current, enabled: !current.enabled }))} aria-label="Toggle CTA library"><span /></button></div>{cta.enabled && <><FieldGroup title="Product or offer"><label>Name<input value={product.name} onChange={(e) => updateProduct({ name: e.target.value })} placeholder="Facebook Ads Masterclass" /></label><label>What problem does it solve?<textarea value={product.description ?? ''} onChange={(e) => updateProduct({ description: e.target.value })} placeholder="Practical tutorials and templates for growing with ads." /></label><label>Selling points<textarea value={product.selling_points.join('\n')} onChange={(e) => updateProduct({ selling_points: e.target.value.split('\n').filter(Boolean) })} placeholder="One point per line" /></label></FieldGroup><FieldGroup title="How should people take action?"><div className="form-grid"><label>CTA type<select value={ctaConfig.type} onChange={(e) => updateCta({ type: e.target.value })}><option>Telegram DM</option><option>Link click</option><option>Join a channel</option><option>Purchase link</option></select></label><label>Telegram username or URL<input value={ctaConfig.telegram_username ?? ctaConfig.destination_url ?? ''} onChange={(e) => updateCta({ telegram_username: e.target.value, destination_url: e.target.value })} placeholder="@support or https://..." /></label><label>Keyword<input value={ctaConfig.keyword ?? ''} onChange={(e) => updateCta({ keyword: e.target.value })} placeholder="ADS" /></label><label>Maximum promotions / week<input type="number" min="0" max="20" value={cta.max_promotions_per_week} onChange={(e) => setCta((current) => ({ ...current, max_promotions_per_week: Number(e.target.value) }))} /></label></div></FieldGroup><FieldGroup title="Promotion style"><div className="chip-grid">{['Soft sell', 'Educational before selling', 'Direct', 'Urgent', 'Curiosity-driven', 'Story-based'].map((item) => <Chip key={item} label={item} selected={cta.promotion_style === item} onClick={() => setCta((current) => ({ ...current, promotion_style: item }))} />)}</div></FieldGroup></>}</section>;
}

function ActivateStep({ channel, identity, brain, cta, publishMode, setPublishMode, testPost, testTopic, setTestTopic, testContext, setTestContext, testType, setTestType, remainingTests, isTesting, generateTest, sendFeedback, feedbackStatus, isSendingFeedback, correctivePromptInput, setCorrectivePromptInput, sendCorrectivePrompt, removeCorrectivePrompt, isSendingCorrectivePrompt, removingCorrectiveIndex, correctivePromptStatus, purchaseCredits, purchasingCredits, canSchedule, canAutoPublish, isFreePlan }: { channel: Channel; identity: IdentityProps['identity']; brain: { writing_dna: WritingDNA; content_types: string[] }; cta: { enabled: boolean; products: ProductOffer[] }; publishMode: 'approval' | 'auto'; setPublishMode: React.Dispatch<React.SetStateAction<'approval' | 'auto'>>; testPost: string; testTopic: string; setTestTopic: React.Dispatch<React.SetStateAction<string>>; testContext: string; setTestContext: React.Dispatch<React.SetStateAction<string>>; testType: string; setTestType: React.Dispatch<React.SetStateAction<string>>; remainingTests: number | null; isTesting: boolean; generateTest: () => Promise<void>; sendFeedback: (feedback: string) => Promise<void>; feedbackStatus: string | null; isSendingFeedback: boolean; correctivePromptInput: string; setCorrectivePromptInput: React.Dispatch<React.SetStateAction<string>>; sendCorrectivePrompt: () => Promise<void>; removeCorrectivePrompt: (index: number) => Promise<void>; isSendingCorrectivePrompt: boolean; removingCorrectiveIndex: number | null; correctivePromptStatus: { type: 'success' | 'error'; message: string } | null; purchaseCredits: (usageType: 'test_generation' | 'style_analysis') => Promise<void>; purchasingCredits: 'test_generation' | 'style_analysis' | null; canSchedule: boolean; canAutoPublish: boolean; isFreePlan: boolean }) {
  const correctivePrompts = brain.writing_dna.corrective_prompts ?? [];
  const purposeLabel: Record<ChannelPurpose, string> = {
    telegram_marketing: 'Telegram Marketing',
    whatsapp_marketing: 'WhatsApp Marketing',
    email_marketing: 'Email Marketing',
  };
  const handleCorrectiveSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    void sendCorrectivePrompt();
  };

  return <section className="onboarding-section"><div className="section-intro"><span className="eyebrow">Part D</span><h1>Review and activate your AI manager</h1><p>{isFreePlan ? 'Generate up to five samples manually. A paid pass is needed to schedule posts.' : 'Try the configured voice, choose publishing behavior, then activate automation.'}</p></div><FieldGroup title="Test your AI" hint={remainingTests === null ? 'Each test uses a limited allowance.' : `${remainingTests} test generation${remainingTests === 1 ? '' : 's'} remaining`}><div className="form-grid"><label>Content type<select value={testType} onChange={(e) => setTestType(e.target.value)}>{CONTENT_TYPES.map((type) => <option key={type}>{type}</option>)}</select></label><label>Topic<input value={testTopic} onChange={(e) => setTestTopic(e.target.value)} placeholder="A topic for this sample" /></label></div><label>Optional context<textarea value={testContext} onChange={(e) => setTestContext(e.target.value)} placeholder="What should this sample emphasize?" /></label><div className="credit-actions"><Button variant="secondary" isLoading={isTesting} onClick={() => void generateTest()} disabled={!testTopic.trim() || remainingTests === 0} leftIcon={<Sparkles size={16} />}>Generate sample</Button>{remainingTests === 0 && !isFreePlan && <Button variant="primary" isLoading={purchasingCredits === 'test_generation'} onClick={() => void purchaseCredits('test_generation')}>Get 5 more for 150 Stars</Button>}</div>{testPost && <div className="test-post"><div className="test-post__label">Generated sample</div><div className="test-post__content">{testPost}</div><div className="feedback-row"><span>How does it feel?</span><button type="button" disabled={isSendingFeedback} onClick={() => void sendFeedback('Sounds like me')}>Sounds like me</button><button type="button" disabled={isSendingFeedback} onClick={() => void sendFeedback('Needs work')}>Needs work</button>{feedbackStatus && <strong className="feedback-status" role="status">{feedbackStatus}</strong>}</div></div>}</FieldGroup><FieldGroup title="Correct how your AI writes" hint={`Send a corrective prompt telling the AI what to change. Every future sample and scheduled ${identity.channel_purpose === 'email_marketing' ? 'email' : 'post'} will write like this.`}><form className="corrective-prompt-bar" onSubmit={handleCorrectiveSubmit}><input type="text" value={correctivePromptInput} onChange={(event) => setCorrectivePromptInput(event.target.value)} maxLength={1000} aria-label="Corrective writing prompt" placeholder="e.g. Never use hashtags, keep paragraphs short, end with a question..." disabled={isSendingCorrectivePrompt} /><Button type="submit" variant="primary" size="sm" isLoading={isSendingCorrectivePrompt} disabled={!correctivePromptInput.trim()} leftIcon={<Send size={15} />}>Send</Button></form>{correctivePromptStatus && <p className={`corrective-prompt-status is-${correctivePromptStatus.type}`} role={correctivePromptStatus.type === 'error' ? 'alert' : 'status'}>{correctivePromptStatus.message}</p>}{correctivePrompts.length > 0 && <ul className="corrective-prompt-list" aria-label="Active corrective writing prompts">{correctivePrompts.map((item, index) => <li key={`${index}-${item}`} className="corrective-prompt-item"><span>{item}</span><button type="button" disabled={removingCorrectiveIndex !== null} onClick={() => void removeCorrectivePrompt(index)} aria-label={`Remove corrective prompt ${index + 1}`}><Trash2 size={14} /></button></li>)}</ul>}</FieldGroup><div className="review-card"><ReviewRow label="Channel" value={channel.name} /><ReviewRow label="Channel purpose" value={purposeLabel[identity.channel_purpose]} /><ReviewRow label="Niche" value={identity.niches.join(', ') || 'Not set'} /><ReviewRow label="Topics" value={identity.topics.join(', ') || 'Not set'} /><ReviewRow label="Audience" value={identity.audience.description || 'Not set'} /><ReviewRow label="Writing style" value={brain.writing_dna.tone.join(', ') || 'Sample-based'} /><ReviewRow label="Corrective rules" value={correctivePrompts.length ? `${correctivePrompts.length} active` : 'None yet'} /><ReviewRow label="Goals" value={identity.conversion_goals.join(', ') || 'Grow and engage'} /><ReviewRow label="CTA library" value={cta.enabled ? `${cta.products[0]?.name || 'Configured offer'}` : 'Skipped for now'} /></div><FieldGroup title="How should publishing work?"><div className="publish-options"><button className={publishMode === 'approval' ? 'is-selected' : ''} onClick={() => setPublishMode('approval')}><strong>Approve before publish</strong><span>{isFreePlan ? 'Manual samples only. This channel will remain unscheduled.' : 'Receive each generated draft and decide when it goes live.'}</span></button>{canAutoPublish && <button className={publishMode === 'auto' ? 'is-selected' : ''} onClick={() => setPublishMode('auto')}><strong>Auto publish</strong><span>Your AI publishes automatically according to the schedule.</span></button>}{!canAutoPublish && canSchedule && <p className="field-group__hint">Auto-publish is available on Starter and Agency. Pro includes review-before-post mode.</p>}</div></FieldGroup><div className="activation-note"><Info size={18} /><span>{canSchedule ? 'Automata TG will only activate after the bot is an administrator with permission to post messages.' : 'This channel will be saved for manual generation only and will not publish on a schedule.'}</span></div></section>;
}

function ReviewRow({ label, value }: { label: string; value: string }) { return <div className="review-row"><span>{label}</span><strong>{value}</strong></div>; }
function FieldGroup({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) { return <div className="field-group"><div className="field-group__heading"><h2>{title}</h2>{hint && <p>{hint}</p>}</div>{children}</div>; }
function Chip({ label, selected, onClick }: { label: string; selected: boolean; onClick: () => void }) { return <button type="button" className={`chip ${selected ? 'is-selected' : ''}`} onClick={onClick}>{selected && <Check size={14} />}{label}</button>; }
