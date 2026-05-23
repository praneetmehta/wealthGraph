import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRightLeft,
  ChevronDown,
  ChevronRight,
  Lightbulb,
  RefreshCw,
  Sparkles,
  Target,
  WifiOff,
} from 'lucide-react';
import type {
  AiDailyBriefItem,
  AiDailyBriefResponse,
  AiStreamProgress,
  BriefItemKind,
  OllamaModelOption,
} from '@features/analytics/services/aiInsightsService';
import AiModelProgress, { type AiGenerationProgress } from '@features/analytics/components/AiModelProgress';
import { DAILY_BRIEF_MODEL_OPTIONS, DAILY_BRIEF_MODEL_TIER_BY_ID, DAILY_BRIEF_MODEL_TIER_LABELS } from '@store/useAiModelStore';

const KIND_META: Record<
  BriefItemKind,
  { label: string; color: string; icon: React.ComponentType<{ className?: string; style?: React.CSSProperties }> }
> = {
  trade: { label: 'Trade', color: '#52c07a', icon: ArrowRightLeft },
  tip: { label: 'Tip', color: '#7aaad4', icon: Lightbulb },
  insight: { label: 'Insight', color: '#c084fc', icon: Sparkles },
  action: { label: 'Action', color: '#d4a84a', icon: Target },
};

function routeForKind(kind: BriefItemKind): string {
  if (kind === 'trade' || kind === 'action') return '/wealth';
  return '/analytics';
}

export function resolveModelOptions(apiModels: OllamaModelOption[], selectedId: string): OllamaModelOption[] {
  const enrich = (option: OllamaModelOption): OllamaModelOption => ({
    ...option,
    tier: option.tier ?? DAILY_BRIEF_MODEL_TIER_BY_ID[option.id] ?? 'balanced',
  });

  if (apiModels.length > 0) {
    return apiModels.map(enrich);
  }

  const fallback = DAILY_BRIEF_MODEL_OPTIONS.map((option) => ({
    id: option.id,
    label: option.label,
    tier: option.tier,
    available: true,
  }));

  if (fallback.some((option) => option.id === selectedId)) {
    return fallback;
  }

  return [...fallback, {
    id: selectedId,
    label: selectedId,
    tier: DAILY_BRIEF_MODEL_TIER_BY_ID[selectedId] ?? 'balanced',
    available: true,
  }];
}

interface BriefModelSelectorProps {
  options: OllamaModelOption[];
  selectedId: string;
  onSelect: (modelId: string) => void;
  disabled?: boolean;
}

const BriefModelSelector: React.FC<BriefModelSelectorProps> = ({
  options,
  selectedId,
  onSelect,
  disabled = false,
}) => (
  <div className="space-y-2">
    <p
      className="text-[10px] font-semibold uppercase tracking-widest"
      style={{ color: 'var(--nav-inactive-icon)' }}
    >
      AI model
    </p>
    <div className="flex flex-wrap gap-2">
      {options.map((option) => {
        const active = option.id === selectedId;
        const tierLabel = DAILY_BRIEF_MODEL_TIER_LABELS[option.tier];
        return (
          <button
            key={option.id}
            type="button"
            disabled={disabled}
            onClick={() => onSelect(option.id)}
            title={option.available ? `${tierLabel} — ${option.label}` : `Run: ollama pull ${option.id}`}
            className="px-3 py-2 rounded-xl text-left transition-all disabled:opacity-50 min-w-[5.5rem]"
            style={{
              backgroundColor: active
                ? 'color-mix(in srgb, var(--green-primary) 22%, var(--bg-input))'
                : 'var(--bg-input)',
              color: active ? 'var(--green-primary)' : 'var(--text-secondary)',
              border: active
                ? '1px solid color-mix(in srgb, var(--green-primary) 45%, transparent)'
                : '1px solid color-mix(in srgb, var(--text-dimmed) 20%, transparent)',
            }}
          >
            <span className="block text-xs font-semibold leading-tight">{tierLabel}</span>
            <span
              className="block text-[10px] leading-tight mt-0.5 truncate max-w-[7rem]"
              style={{ color: active ? 'inherit' : 'var(--text-dimmed)', opacity: active ? 0.85 : 1 }}
            >
              {option.label}
              {!option.available ? ' · pull needed' : ''}
            </span>
          </button>
        );
      })}
    </div>
  </div>
);

interface AiSuggestionCardProps {
  item: AiDailyBriefItem;
  compact?: boolean;
  /** When true, tap expands detail in place instead of navigating away. */
  expandable?: boolean;
}

const AiSuggestionCard: React.FC<AiSuggestionCardProps> = ({
  item,
  compact = false,
  expandable = false,
}) => {
  const navigate = useNavigate();
  const [expanded, setExpanded] = useState(false);
  const meta = KIND_META[item.kind];
  const Icon = meta.icon;

  const handleClick = () => {
    if (expandable) {
      setExpanded((open) => !open);
      return;
    }
    navigate(routeForKind(item.kind));
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      aria-expanded={expandable ? expanded : undefined}
      className={`finance-card p-4 w-full text-left transition-opacity hover:opacity-95 active:scale-[0.99] flex flex-col ${
        expandable && expanded ? '' : compact ? 'min-h-[108px]' : 'min-h-[120px]'
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-2 min-w-0">
          <div
            className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0"
            style={{ backgroundColor: `color-mix(in srgb, ${meta.color} 18%, transparent)` }}
          >
            <Icon className="w-3.5 h-3.5" style={{ color: meta.color }} />
          </div>
          <span
            className="text-[10px] font-bold uppercase tracking-wider truncate"
            style={{ color: meta.color }}
          >
            {meta.label}
          </span>
        </div>
        <span
          className="inline-flex items-center gap-1 text-[9px] font-semibold uppercase tracking-wide px-2 py-0.5 rounded-full shrink-0"
          style={{
            backgroundColor: 'color-mix(in srgb, #c084fc 18%, transparent)',
            color: '#c084fc',
          }}
        >
          <Sparkles className="w-3 h-3" />
          AI
        </span>
      </div>
      <p
        className={`text-sm font-semibold leading-snug mb-1.5 ${
          expandable && expanded ? '' : 'line-clamp-2'
        }`}
        style={{ color: 'var(--text-primary)' }}
      >
        {item.title}
      </p>
      <p
        className={`text-xs leading-relaxed flex-1 ${
          expandable && expanded ? '' : compact ? 'line-clamp-3' : 'line-clamp-4'
        }`}
        style={{ color: 'var(--text-secondary)' }}
      >
        {item.detail}
      </p>
      <div className="flex justify-end mt-2">
        {expandable ? (
          <ChevronDown
            className={`w-4 h-4 transition-transform duration-200 ${expanded ? 'rotate-180' : ''}`}
            style={{ color: 'var(--text-dimmed)' }}
          />
        ) : (
          <ChevronRight className="w-4 h-4" style={{ color: 'var(--text-dimmed)' }} />
        )}
      </div>
    </button>
  );
};

interface AiSuggestionsPanelProps {
  brief: AiDailyBriefResponse | null;
  isGenerating: boolean;
  isLoadingCache: boolean;
  progress: AiStreamProgress | null;
  generateError: string | null;
  dailyBriefModel: string;
  modelOptions: OllamaModelOption[];
  modelMismatch: boolean;
  isOffline: boolean;
  offlineMessage?: string;
  onSelectModel: (modelId: string) => void;
  onGenerate: () => void;
  /** sidebar = empty-state column; banner = full-width row when results exist */
  layout?: 'sidebar' | 'banner';
}

const AiSuggestionsPanel: React.FC<AiSuggestionsPanelProps> = ({
  brief,
  isGenerating,
  isLoadingCache,
  progress,
  generateError,
  dailyBriefModel,
  modelOptions,
  modelMismatch,
  isOffline,
  offlineMessage,
  onSelectModel,
  onGenerate,
  layout = 'sidebar',
}) => {
  const resolvedOptions = resolveModelOptions(modelOptions, dailyBriefModel);
  const items = brief?.items.slice(0, 3) ?? [];
  const isBanner = layout === 'banner';
  const showHeadline = Boolean(brief?.headline && !isGenerating);

  const controlsFooter = (
    <>
      <BriefModelSelector
        options={resolvedOptions}
        selectedId={dailyBriefModel}
        onSelect={onSelectModel}
        disabled={isGenerating}
      />

      {generateError ? (
        <p className="text-xs leading-relaxed" style={{ color: '#e06c6c' }}>
          {generateError}
        </p>
      ) : null}

      {brief?.source === 'ai' && brief.model && !isGenerating ? (
        <p className="text-[10px] shrink-0" style={{ color: 'var(--text-dimmed)' }}>
          Powered by {brief.model}
          {brief.generated_at ? ` · ${new Date(brief.generated_at).toLocaleString('en-US', {
            month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
          })}` : ''}
        </p>
      ) : null}
    </>
  );

  return (
    <div
      className={`finance-card p-5 lg:p-6 space-y-4 ${
        isBanner ? '' : 'h-full flex flex-col'
      }`}
      style={{ backgroundColor: 'var(--bg-elevated)' }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1 min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 shrink-0" style={{ color: '#c084fc' }} />
            <p
              className="text-[11px] font-semibold uppercase tracking-widest"
              style={{ color: 'var(--nav-inactive-icon)' }}
            >
              AI suggestions
            </p>
          </div>
          {!isBanner ? (
            <p className="text-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              {showHeadline
                ? brief?.headline
                : 'Model-driven trade ideas and portfolio tips for today.'}
            </p>
          ) : null}
        </div>
        {brief && !isGenerating ? (
          <button
            type="button"
            onClick={onGenerate}
            disabled={isGenerating}
            className="p-2 rounded-full shrink-0 transition-opacity hover:opacity-80 disabled:opacity-50"
            style={{ backgroundColor: 'var(--bg-input)', color: 'var(--text-secondary)' }}
            aria-label="Regenerate AI suggestions"
            title="Regenerate AI suggestions"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        ) : null}
      </div>

      {isBanner && showHeadline ? (
        <p className="text-base lg:text-lg font-semibold leading-snug -mt-1" style={{ color: 'var(--text-primary)' }}>
          {brief?.headline}
        </p>
      ) : null}

      {modelMismatch && !isGenerating ? (
        <p
          className="text-xs px-3 py-2 rounded-xl"
          style={{
            backgroundColor: 'color-mix(in srgb, var(--bg-input) 80%, transparent)',
            color: 'var(--text-dimmed)',
          }}
        >
          Showing brief from {brief?.model}. Refresh to regenerate with {dailyBriefModel}.
        </p>
      ) : null}

      {(brief?.source === 'fallback' || isOffline) && !isGenerating ? (
        <div
          className="flex items-center gap-2 px-3 py-2 rounded-xl text-xs"
          style={{
            backgroundColor: 'color-mix(in srgb, #d4a84a 12%, transparent)',
            color: 'var(--text-secondary)',
          }}
        >
          <WifiOff className="w-3.5 h-3.5 shrink-0" />
          <span>
            {brief?.source === 'fallback'
              ? (offlineMessage
                ? `Rule-based brief — ${offlineMessage}`
                : 'Rule-based brief — local AI was not used for this result.')
              : (offlineMessage ?? 'Local AI offline')}
          </span>
        </div>
      ) : null}

      {isGenerating ? (
        <AiModelProgress
          className="!p-0 !bg-transparent !border-0"
          progress={progress ? {
            type: 'progress',
            phase: progress.phase as AiGenerationProgress['phase'],
            progress: progress.progress,
            message: progress.message,
            estimated: progress.estimated,
            approx_tokens: progress.approx_tokens,
          } : {
            type: 'progress',
            phase: 'preparing',
            progress: 4,
            message: 'Generating AI suggestions…',
          }}
        />
      ) : items.length > 0 ? (
        <div className={isBanner
          ? 'grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3'
          : 'space-y-3 flex-1'}>
          {items.map((item, index) => (
            <AiSuggestionCard
              key={`${item.kind}-${item.title}-${index}`}
              item={item}
              compact={isBanner}
            />
          ))}
        </div>
      ) : (
        <div className="space-y-4 flex-1 flex flex-col">
          <p className="text-sm leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
            {isLoadingCache
              ? 'Loading saved suggestions…'
              : 'Generate a daily brief to get three personalised suggestions alongside your rotating portfolio facts.'}
          </p>
          {!isGenerating ? (
            <button
              type="button"
              onClick={onGenerate}
              className="w-full py-3 rounded-xl text-sm font-semibold transition-opacity hover:opacity-90 mt-auto"
              style={{
                backgroundColor: 'var(--green-primary)',
                color: '#000',
              }}
            >
              Generate AI suggestions
            </button>
          ) : null}
        </div>
      )}

      {isBanner ? (
        <div
          className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4 pt-3"
          style={{ borderTop: '1px solid var(--glass-border)' }}
        >
          <div className="flex-1 min-w-0">
            <BriefModelSelector
              options={resolvedOptions}
              selectedId={dailyBriefModel}
              onSelect={onSelectModel}
              disabled={isGenerating}
            />
          </div>
          <div className="flex flex-col items-start lg:items-end gap-1 shrink-0">
            {generateError ? (
              <p className="text-xs leading-relaxed" style={{ color: '#e06c6c' }}>
                {generateError}
              </p>
            ) : null}
            {brief?.source === 'ai' && brief.model && !isGenerating ? (
              <p className="text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
                Powered by {brief.model}
                {brief.generated_at ? ` · ${new Date(brief.generated_at).toLocaleString('en-US', {
                  month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
                })}` : ''}
              </p>
            ) : null}
          </div>
        </div>
      ) : (
        controlsFooter
      )}
    </div>
  );
};

export { BriefModelSelector, AiSuggestionCard };
export default AiSuggestionsPanel;
