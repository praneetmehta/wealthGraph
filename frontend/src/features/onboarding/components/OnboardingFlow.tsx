import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronLeft, ChevronRight, Check, Loader2, TrendingUp, Sparkles } from 'lucide-react';
import onboardingService from '../services/onboardingService';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import { COMMON_CURRENCY_OPTIONS, DEFAULT_DISPLAY_CURRENCIES } from '@/constants/currencies';

/* ── Question config ─────────────────────────────────── */
interface Option { value: string; label: string; emoji?: string; description?: string; color?: string }
interface ScaleOption { value: number; label: string; description: string; color: string }
interface Question {
  id: string;
  type: 'chips' | 'icon_grid' | 'scale' | 'multi_chips' | 'currency_picker';
  title: string;
  subtitle: string;
  required?: boolean;
  options?: Option[];
  scaleOptions?: ScaleOption[];
}

const QUESTIONS: Question[] = [
  {
    id: 'age_bracket',
    type: 'chips',
    title: 'How old are you?',
    subtitle: 'Helps calibrate default risk tolerance and time horizon expectations.',
    options: [
      { value: 'under_25', label: 'Under 25' }, { value: '25_34', label: '25–34' },
      { value: '35_44', label: '35–44' },        { value: '45_54', label: '45–54' },
      { value: '55_64', label: '55–64' },        { value: '65_plus', label: '65+' },
    ],
  },
  {
    id: 'investment_goal',
    type: 'icon_grid',
    title: "What's your primary goal?",
    subtitle: 'Shapes how we frame your portfolio analysis and recommendations.',
    options: [
      { value: 'grow_wealth',      label: 'Grow Wealth',      emoji: '📈', description: 'Maximize long-term returns'  },
      { value: 'generate_income',  label: 'Generate Income',  emoji: '💰', description: 'Steady cash flow'            },
      { value: 'preserve_capital', label: 'Preserve Capital', emoji: '🛡️', description: 'Protect what you have'       },
      { value: 'reach_goal',       label: 'Reach a Goal',     emoji: '🎯', description: 'Save for something specific' },
    ],
  },
  {
    id: 'risk_appetite',
    type: 'scale',
    title: 'How much risk can you handle?',
    subtitle: 'This calibrates how we weight volatility and drawdowns in your analytics.',
    scaleOptions: [
      { value: 1, label: 'Conservative', description: 'Capital safety first',          color: '#3b82f6' },
      { value: 2, label: 'Cautious',     description: 'Modest growth, low drawdowns',  color: '#6366f1' },
      { value: 3, label: 'Balanced',     description: 'Equal growth and stability',    color: '#a855f7' },
      { value: 4, label: 'Growth',       description: 'Accept volatility for returns', color: '#f59e0b' },
      { value: 5, label: 'Aggressive',   description: 'Maximum returns, high risk',    color: '#f87171' },
    ],
  },
  {
    id: 'horizon',
    type: 'chips',
    title: "What's your investment horizon?",
    subtitle: 'How long can you comfortably leave money invested?',
    options: [
      { value: 'under_1yr', label: '< 1 yr'   },
      { value: '1_3yr',     label: '1–3 yr'   },
      { value: '3_5yr',     label: '3–5 yr'   },
      { value: '5_10yr',    label: '5–10 yr'  },
      { value: '10yr_plus', label: '10+ yr'   },
    ],
  },
  {
    id: 'asset_interests',
    type: 'multi_chips',
    title: 'Which assets interest you?',
    subtitle: 'Select all that apply — we prioritize these in insights.',
    options: [
      { value: 'stocks',      label: 'Stocks',       emoji: '📊', color: '#4ade80' },
      { value: 'crypto',      label: 'Crypto',        emoji: '🪙', color: '#a855f7' },
      { value: 'real_estate', label: 'Real Estate',   emoji: '🏘️', color: '#3b82f6' },
      { value: 'bonds',       label: 'Bonds & Cash',  emoji: '💵', color: '#67e8f9' },
      { value: 'business',    label: 'Business',      emoji: '🏢', color: '#f59e0b' },
    ],
  },
  {
    id: 'experience',
    type: 'icon_grid',
    title: "What's your investing experience?",
    subtitle: 'Calibrates depth of explanations and analytics complexity.',
    options: [
      { value: 'beginner',    label: 'Just Starting', emoji: '🌱', description: '< 1 year'  },
      { value: 'learning',    label: 'Learning',      emoji: '📚', description: '1–3 years' },
      { value: 'experienced', label: 'Experienced',   emoji: '🎯', description: '3–7 years' },
      { value: 'expert',      label: 'Expert',        emoji: '🏆', description: '7+ years'  },
    ],
  },
  {
    id: 'display_currencies',
    type: 'currency_picker',
    title: 'Which currencies do you track?',
    subtitle: 'Pick up to 3 — quick-switch between them on your wealth dashboard.',
    required: true,
  },
  {
    id: 'monthly_budget',
    type: 'chips',
    title: 'Monthly investment budget?',
    subtitle: 'Optional — skip if you prefer not to share.',
    required: false,
    options: [
      { value: 'under_500',  label: '< $500'    },
      { value: '500_2k',     label: '$500–$2k'  },
      { value: '2k_10k',     label: '$2k–$10k'  },
      { value: '10k_plus',   label: '$10k+'     },
      { value: 'prefer_not', label: 'Skip'      },
    ],
  },
];

/* ── Slide variants ──────────────────────────────────── */
const variants = {
  enter: (dir: number) => ({ x: dir * 48, opacity: 0 }),
  center: { x: 0, opacity: 1, transition: { type: 'spring' as const, damping: 28, stiffness: 300 } },
  exit: (dir: number) => ({ x: dir * -48, opacity: 0, transition: { duration: 0.14 } }),
};

/* ── Answer sub-components ───────────────────────────── */
const chipBase = "px-4 py-2.5 rounded-full text-sm font-medium transition-all duration-150 border";

const ChipsAnswer: React.FC<{ options: Option[]; value: string; onChange: (v: string) => void }> = ({ options, value, onChange }) => (
  <div className="flex flex-wrap gap-2.5">
    {options.map(o => {
      const sel = o.value === value;
      return (
        <button
          key={o.value}
          onClick={() => onChange(o.value)}
          className={chipBase}
          style={{
            backgroundColor: sel ? 'var(--text-primary)' : 'var(--bg-input)',
            borderColor: sel ? 'var(--text-primary)' : 'var(--glass-border)',
            color: sel ? 'var(--bg-base)' : 'var(--text-secondary)',
          }}
        >
          {o.label}
        </button>
      );
    })}
  </div>
);

const MultiChipsAnswer: React.FC<{ options: Option[]; value: string[]; onChange: (v: string[]) => void }> = ({ options, value = [], onChange }) => (
  <div className="flex flex-wrap gap-2.5">
    {options.map(o => {
      const sel = value.includes(o.value);
      return (
        <button
          key={o.value}
          onClick={() => onChange(sel ? value.filter(v => v !== o.value) : [...value, o.value])}
          className={`${chipBase} flex items-center gap-1.5`}
          style={{
            backgroundColor: sel ? `${o.color}20` : 'var(--bg-input)',
            borderColor: sel ? `${o.color}50` : 'var(--glass-border)',
            color: sel ? o.color : 'var(--text-secondary)',
          }}
        >
          {o.emoji && <span>{o.emoji}</span>}
          {o.label}
        </button>
      );
    })}
  </div>
);

const IconGridAnswer: React.FC<{ options: Option[]; value: string; onChange: (v: string) => void }> = ({ options, value, onChange }) => (
  <div className="grid grid-cols-2 gap-3">
    {options.map(o => {
      const sel = o.value === value;
      return (
        <button
          key={o.value}
          onClick={() => onChange(o.value)}
          className="flex flex-col items-start gap-2 p-4 rounded-xl transition-all duration-150 text-left"
          style={{
            backgroundColor: sel ? 'rgba(255,255,255,0.08)' : 'var(--bg-input)',
            border: sel ? '1px solid rgba(255,255,255,0.25)' : '1px solid var(--glass-border)',
          }}
        >
          <span className="text-xl">{o.emoji}</span>
          <div>
            <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>{o.label}</p>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-dimmed)' }}>{o.description}</p>
          </div>
          {sel && (
            <div className="absolute top-2 right-2 w-4 h-4 rounded-full flex items-center justify-center"
                 style={{ backgroundColor: 'var(--green-primary)' }}>
              <Check className="w-2.5 h-2.5 text-black" />
            </div>
          )}
        </button>
      );
    })}
  </div>
);

const ScaleAnswer: React.FC<{ options: ScaleOption[]; value: number; onChange: (v: number) => void }> = ({ options, value, onChange }) => (
  <div className="space-y-2.5">
    {options.map(o => {
      const sel = o.value === value;
      return (
        <button
          key={o.value}
          onClick={() => onChange(o.value)}
          className="w-full flex items-center gap-4 p-3.5 rounded-xl transition-all duration-150 text-left"
          style={{
            backgroundColor: sel ? `${o.color}15` : 'var(--bg-input)',
            border: sel ? `1px solid ${o.color}50` : '1px solid var(--glass-border)',
          }}
        >
          <div className="w-2 h-8 rounded-full shrink-0" style={{ backgroundColor: o.color, opacity: sel ? 1 : 0.3 }} />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-semibold" style={{ color: sel ? o.color : 'var(--text-primary)' }}>{o.label}</p>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-dimmed)' }}>{o.description}</p>
          </div>
          {sel && <Check className="w-4 h-4 shrink-0" style={{ color: o.color }} />}
        </button>
      );
    })}
  </div>
);

const CurrencyPickerAnswer: React.FC<{
  value: string[];
  onChange: (v: string[]) => void;
  max?: number;
}> = ({ value, onChange, max = 3 }) => (
  <div className="space-y-3">
    <p className="text-xs tabular" style={{ color: 'var(--text-dimmed)' }}>
      {value.length} / {max} selected
    </p>
    <div className="flex flex-wrap gap-2.5">
      {COMMON_CURRENCY_OPTIONS.map(o => {
        const sel = value.includes(o.code);
        const atMax = value.length >= max && !sel;
        return (
          <button
            key={o.code}
            type="button"
            disabled={atMax}
            onClick={() => {
              if (sel) onChange(value.filter(c => c !== o.code));
              else if (value.length < max) onChange([...value, o.code]);
            }}
            className={`${chipBase} flex items-center gap-2 disabled:opacity-35`}
            style={{
              backgroundColor: sel ? 'var(--text-primary)' : 'var(--bg-input)',
              borderColor: sel ? 'var(--text-primary)' : 'var(--glass-border)',
              color: sel ? 'var(--bg-base)' : 'var(--text-secondary)',
            }}
          >
            <span className="text-xs font-bold tabular">{o.code}</span>
            <span className="text-xs opacity-80">{o.label}</span>
          </button>
        );
      })}
    </div>
  </div>
);

/* ── Main component ──────────────────────────────────── */
interface OnboardingFlowProps { onComplete: () => void }

const OnboardingFlow: React.FC<OnboardingFlowProps> = ({ onComplete }) => {
  const [step, setStep] = useState(-1);       // -1=intro, 0..N-1=questions, N=done
  const [answers, setAnswers] = useState<Record<string, any>>({
    display_currencies: [...DEFAULT_DISPLAY_CURRENCIES],
  });
  const [direction, setDirection] = useState(1);
  const [saving, setSaving] = useState(false);

  const applyProfileCurrencies = (profile: {
    display_currency?: string;
    display_currencies?: string[];
  }) => {
    useDisplayCurrencyStore.getState().setFromProfile(
      profile.display_currency || DEFAULT_DISPLAY_CURRENCIES[0],
      profile.display_currencies?.length ? profile.display_currencies : [...DEFAULT_DISPLAY_CURRENCIES],
    );
  };

  const total = QUESTIONS.length;
  const isIntro = step === -1;
  const isDone  = step === total;
  const q = (!isIntro && !isDone) ? QUESTIONS[step] : null;

  const canAdvance = (): boolean => {
    if (isIntro || isDone) return true;
    if (q!.required === false) return true;
    const a = answers[q!.id];
    if (q!.type === 'currency_picker') {
      return Array.isArray(a) && a.length >= 1 && a.length <= 3;
    }
    if (q!.type === 'multi_chips') return Array.isArray(a) && a.length > 0;
    return a != null && a !== '';
  };

  const goNext = async () => {
    if (step === total - 1) {
      setSaving(true);
      try {
        const profile = await onboardingService.saveOnboarding({
          ...answers,
          completed_at: new Date().toISOString(),
        });
        applyProfileCurrencies(profile);
      } catch { /* fail silently — profile saved best-effort */ }
      setSaving(false);
    }
    setDirection(1);
    setStep(s => s + 1);
  };

  const goBack = () => { setDirection(-1); setStep(s => s - 1); };

  const skip = async () => {
    try {
      const profile = await onboardingService.saveOnboarding({
        ...answers,
        display_currencies: answers.display_currencies ?? [...DEFAULT_DISPLAY_CURRENCIES],
        skipped: true,
        completed_at: new Date().toISOString(),
      });
      applyProfileCurrencies(profile);
    } catch { /* best-effort */ }
    onComplete();
  };

  const setAnswer = (id: string, value: any) => setAnswers(prev => ({ ...prev, [id]: value }));

  /* ── Inner content (shared between mobile + desktop) ── */
  const renderAnswer = () => {
    if (!q) return null;
    const val = answers[q.id];
    switch (q.type) {
      case 'chips':
        return <ChipsAnswer options={q.options!} value={val ?? ''} onChange={v => setAnswer(q.id, v)} />;
      case 'multi_chips':
        return <MultiChipsAnswer options={q.options!} value={val ?? []} onChange={v => setAnswer(q.id, v)} />;
      case 'icon_grid':
        return <IconGridAnswer options={q.options!} value={val ?? ''} onChange={v => setAnswer(q.id, v)} />;
      case 'scale':
        return <ScaleAnswer options={q.scaleOptions!} value={val ?? 0} onChange={v => setAnswer(q.id, v)} />;
      case 'currency_picker':
        return (
          <CurrencyPickerAnswer
            value={val ?? [...DEFAULT_DISPLAY_CURRENCIES]}
            onChange={v => setAnswer(q.id, v)}
          />
        );
    }
  };

  const content = (
    <div className="flex flex-col flex-1 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-5 shrink-0">
        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-lg flex items-center justify-center"
               style={{ backgroundColor: 'rgba(74,222,128,0.15)' }}>
            <TrendingUp className="w-3.5 h-3.5" style={{ color: '#4ade80' }} />
          </div>
          {!isIntro && !isDone && (
            <span className="text-xs tabular" style={{ color: 'var(--text-dimmed)' }}>
              {step + 1} / {total}
            </span>
          )}
        </div>
        {!isDone && (
          <button onClick={skip} className="text-xs transition-colors hover:underline"
                  style={{ color: 'var(--text-dimmed)' }}>
            Skip for now
          </button>
        )}
      </div>

      {/* Progress bar */}
      {!isIntro && !isDone && (
        <div className="flex gap-1 px-6 shrink-0">
          {QUESTIONS.map((_, i) => (
            <div key={i} className="h-0.5 flex-1 rounded-full transition-all duration-300"
                 style={{ backgroundColor: i <= step ? 'var(--green-primary)' : 'rgba(255,255,255,0.10)' }} />
          ))}
        </div>
      )}

      {/* Animated slide content */}
      <div className="flex-1 overflow-y-auto no-scrollbar">
        <AnimatePresence mode="wait" custom={direction}>
          <motion.div
            key={step}
            custom={direction}
            variants={variants}
            initial="enter"
            animate="center"
            exit="exit"
            className="px-6 py-6"
          >
            {/* Intro slide */}
            {isIntro && (
              <div className="flex flex-col gap-6 pt-4">
                <div>
                  <div className="flex items-center gap-2 mb-4">
                    <Sparkles className="w-4 h-4" style={{ color: '#4ade80' }} />
                    <span className="text-xs uppercase tracking-widest" style={{ color: 'var(--text-dimmed)' }}>
                      Quick Setup
                    </span>
                  </div>
                  <h1 className="text-2xl font-bold tracking-tight leading-snug"
                      style={{ color: 'var(--text-primary)' }}>
                    Let's personalize<br />your experience
                  </h1>
                  <p className="mt-3 text-sm leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
                    8 quick questions to build your financial profile. We use this to tailor insights,
                    weight analytics, and surface smarter suggestions just for you.
                  </p>
                </div>
                <div className="space-y-2.5">
                  {['Personalized portfolio insights', 'AI-weighted risk analytics', 'Smarter asset suggestions'].map(label => (
                    <div key={label} className="flex items-center gap-3">
                      <div className="w-5 h-5 rounded-full flex items-center justify-center shrink-0"
                           style={{ backgroundColor: 'rgba(74,222,128,0.15)' }}>
                        <Check className="w-3 h-3" style={{ color: '#4ade80' }} />
                      </div>
                      <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>{label}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Question slide */}
            {q && (
              <div className="space-y-5">
                <div>
                  <h2 className="text-lg font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                    {q.title}
                  </h2>
                  <p className="mt-1.5 text-sm" style={{ color: 'var(--text-dimmed)' }}>{q.subtitle}</p>
                </div>
                {renderAnswer()}
              </div>
            )}

            {/* Done slide */}
            {isDone && (
              <div className="flex flex-col items-center text-center gap-5 pt-6">
                <motion.div
                  initial={{ scale: 0.5, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ type: 'spring', damping: 14, stiffness: 200, delay: 0.1 }}
                  className="w-16 h-16 rounded-full flex items-center justify-center"
                  style={{ backgroundColor: 'rgba(74,222,128,0.15)', border: '1px solid rgba(74,222,128,0.25)' }}
                >
                  <Check className="w-8 h-8" style={{ color: '#4ade80' }} />
                </motion.div>
                <div>
                  <h2 className="text-xl font-bold" style={{ color: 'var(--text-primary)' }}>Profile complete!</h2>
                  <p className="mt-2 text-sm" style={{ color: 'var(--text-dimmed)' }}>
                    Your preference vector is saved. We'll use it to personalize your analytics and suggestions.
                  </p>
                </div>
                <div className="w-full space-y-2 text-left">
                  {[
                    { label: 'Goal',  value: QUESTIONS[1].options?.find(o => o.value === answers.investment_goal)?.label },
                    { label: 'Risk',  value: QUESTIONS[2].scaleOptions?.find(o => o.value === answers.risk_appetite)?.label },
                    { label: 'Horizon', value: QUESTIONS[3].options?.find(o => o.value === answers.horizon)?.label },
                    { label: 'Currencies', value: (answers.display_currencies as string[] | undefined)?.join(', ') },
                  ].filter(r => r.value).map(row => (
                    <div key={row.label} className="flex items-center justify-between px-4 py-2.5 rounded-xl"
                         style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}>
                      <span className="text-xs" style={{ color: 'var(--text-dimmed)' }}>{row.label}</span>
                      <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{row.value}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Footer navigation */}
      <div className="px-6 pb-8 pt-3 flex gap-3 shrink-0">
        {!isIntro && !isDone && (
          <button
            onClick={goBack}
            className="p-3 rounded-full transition-colors hover:bg-white/10"
            style={{ color: 'var(--text-dimmed)' }}
          >
            <ChevronLeft className="w-5 h-5" />
          </button>
        )}
        <button
          onClick={isDone ? onComplete : goNext}
          disabled={saving || (!isDone && !canAdvance())}
          className="flex-1 py-3.5 rounded-full text-sm font-semibold transition-all disabled:opacity-30 flex items-center justify-center gap-2 hover:opacity-90"
          style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
        >
          {saving ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : isDone ? (
            'Go to Dashboard'
          ) : isIntro ? (
            <><span>Get Started</span><ChevronRight className="w-4 h-4" /></>
          ) : (
            <><span>{step === total - 1 ? 'Finish' : 'Continue'}</span><ChevronRight className="w-4 h-4" /></>
          )}
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* ── Desktop backdrop ── */}
      <motion.div
        className="hidden lg:block fixed inset-0 z-[60]"
        style={{ backgroundColor: 'rgba(0,0,0,0.75)', backdropFilter: 'blur(10px)', WebkitBackdropFilter: 'blur(10px)' }}
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }}
      />

      {/* ── Mobile: full-screen ── */}
      <motion.div
        className="lg:hidden fixed inset-0 z-[61] flex flex-col"
        style={{ backgroundColor: 'var(--bg-base)' }}
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }}
      >
        {content}
      </motion.div>

      {/* ── Desktop: centered modal ── */}
      <motion.div
        className="hidden lg:flex fixed inset-0 z-[61] items-center justify-center p-6"
        initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }}
      >
        <motion.div
          className="w-full max-w-lg rounded-2xl overflow-hidden flex flex-col shadow-2xl"
          style={{
            backgroundColor: 'var(--bg-surface)',
            border: '1px solid var(--glass-border)',
            maxHeight: '88vh',
          }}
          initial={{ y: 20, scale: 0.97 }}
          animate={{ y: 0, scale: 1 }}
          transition={{ type: 'spring', damping: 28, stiffness: 280 }}
        >
          {content}
        </motion.div>
      </motion.div>
    </>
  );
};

export default OnboardingFlow;
