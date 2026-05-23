import React, { useEffect, useState } from 'react';
import { ChevronDown, RefreshCw, Sparkles, WifiOff } from 'lucide-react';
import type { AiStreamProgress, OllamaModelOption } from '@features/analytics/services/aiInsightsService';
import AiModelProgress, { type AiGenerationProgress } from '@features/analytics/components/AiModelProgress';
import {
  AiSuggestionCard,
  BriefModelSelector,
  resolveModelOptions,
} from '@features/today/components/AiSuggestionsPanel';
import type { NewsActionableInsightsResponse } from '../services/newsService';

interface NewsActionableInsightsPanelProps {
  categoryId: string;
  categoryLabel: string;
  insights: NewsActionableInsightsResponse | null;
  isGenerating: boolean;
  isLoadingCache: boolean;
  progress: AiStreamProgress | null;
  generateError: string | null;
  dailyBriefModel: string;
  modelOptions: OllamaModelOption[];
  modelMismatch: boolean;
  onSelectModel: (modelId: string) => void;
  onGenerate: () => void;
}

const NewsActionableInsightsPanel: React.FC<NewsActionableInsightsPanelProps> = ({
  categoryId,
  categoryLabel,
  insights,
  isGenerating,
  isLoadingCache,
  progress,
  generateError,
  dailyBriefModel,
  modelOptions,
  modelMismatch,
  onSelectModel,
  onGenerate,
}) => {
  const [expanded, setExpanded] = useState(false);
  const resolvedOptions = resolveModelOptions(modelOptions, dailyBriefModel);
  const items = insights?.items.slice(0, 3) ?? [];
  const hasInsights = items.length > 0;
  const showHeadline = Boolean(insights?.headline && !isGenerating);

  useEffect(() => {
    if (!insights || insights.category_id !== categoryId) {
      setExpanded(false);
      return;
    }
    setExpanded(insights.items.length > 0);
  }, [categoryId, insights?.category_id, insights?.items.length]);

  useEffect(() => {
    if (isGenerating) {
      setExpanded(true);
    }
  }, [isGenerating]);

  const summaryText = showHeadline
    ? insights?.headline
    : hasInsights
      ? `${items.length} insight${items.length === 1 ? '' : 's'} ready`
      : isLoadingCache
        ? 'Loading saved insights…'
        : `Connect ${categoryLabel} headlines to your holdings with local AI.`;

  return (
    <div
      className="finance-card mb-6 overflow-hidden"
      style={{ backgroundColor: 'var(--bg-elevated)' }}
    >
      <div className="flex items-start gap-2 p-5 lg:p-6 pb-0">
        <button
          type="button"
          onClick={() => setExpanded((open) => !open)}
          className="flex items-start gap-3 min-w-0 flex-1 text-left rounded-xl -m-2 p-2 transition-opacity hover:opacity-90"
          aria-expanded={expanded}
        >
          <ChevronDown
            className={`w-4 h-4 shrink-0 mt-0.5 transition-transform duration-200 ${expanded ? 'rotate-0' : '-rotate-90'}`}
            style={{ color: 'var(--text-dimmed)' }}
          />
          <div className="space-y-1 min-w-0 flex-1">
            <div className="flex items-center gap-2 flex-wrap">
              <Sparkles className="w-4 h-4 shrink-0" style={{ color: '#c084fc' }} />
              <p
                className="text-[11px] font-semibold uppercase tracking-widest"
                style={{ color: 'var(--nav-inactive-icon)' }}
              >
                Actionable insights
              </p>
              {hasInsights && !expanded ? (
                <span
                  className="text-[10px] font-semibold px-2 py-0.5 rounded-full"
                  style={{
                    backgroundColor: 'color-mix(in srgb, #c084fc 18%, transparent)',
                    color: '#c084fc',
                  }}
                >
                  {items.length}
                </span>
              ) : null}
              {isGenerating ? (
                <span
                  className="text-[10px] font-semibold px-2 py-0.5 rounded-full animate-pulse"
                  style={{
                    backgroundColor: 'color-mix(in srgb, var(--green-primary) 18%, transparent)',
                    color: 'var(--green-primary)',
                  }}
                >
                  Generating…
                </span>
              ) : null}
            </div>
            <p
              className={`text-sm leading-relaxed ${expanded ? '' : 'line-clamp-1'}`}
              style={{ color: 'var(--text-secondary)' }}
            >
              {summaryText}
            </p>
          </div>
        </button>

        <div className="flex items-center gap-1 shrink-0">
          {hasInsights && !isGenerating ? (
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation();
                onGenerate();
              }}
              className="p-2 rounded-full transition-opacity hover:opacity-80"
              style={{ backgroundColor: 'var(--bg-input)', color: 'var(--text-secondary)' }}
              aria-label="Regenerate news insights"
              title="Regenerate news insights"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          ) : null}
          {!hasInsights && !isGenerating && !isLoadingCache ? (
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation();
                setExpanded(true);
                onGenerate();
              }}
              className="px-3 py-1.5 rounded-full text-xs font-semibold transition-opacity hover:opacity-90 whitespace-nowrap"
              style={{ backgroundColor: 'var(--green-primary)', color: '#000' }}
            >
              Generate
            </button>
          ) : null}
        </div>
      </div>

      {expanded ? (
        <div className="px-5 lg:px-6 pb-5 lg:pb-6 pt-4 space-y-4">
          {modelMismatch && !isGenerating ? (
            <p
              className="text-xs px-3 py-2 rounded-xl"
              style={{
                backgroundColor: 'color-mix(in srgb, var(--bg-input) 80%, transparent)',
                color: 'var(--text-dimmed)',
              }}
            >
              Showing insights from {insights?.model}. Regenerate to use {dailyBriefModel}.
            </p>
          ) : null}

          {insights?.source === 'fallback' && !isGenerating ? (
            <div
              className="flex items-center gap-2 px-3 py-2 rounded-xl text-xs"
              style={{
                backgroundColor: 'color-mix(in srgb, #d4a84a 12%, transparent)',
                color: 'var(--text-secondary)',
              }}
            >
              <WifiOff className="w-3.5 h-3.5 shrink-0" />
              <span>Rule-based insights — local AI was not used for this result.</span>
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
                message: 'Generating insights…',
              }}
            />
          ) : hasInsights ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {items.map((item, index) => (
                <AiSuggestionCard
                  key={`${item.kind}-${item.title}-${index}`}
                  item={item}
                  compact
                  expandable
                />
              ))}
            </div>
          ) : (
            <div className="space-y-4">
              <p className="text-sm leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
                {isLoadingCache
                  ? 'Loading saved insights…'
                  : 'Generate insights to see how today\'s headlines relate to your portfolio in this category.'}
              </p>
              {!isGenerating ? (
                <button
                  type="button"
                  onClick={onGenerate}
                  className="w-full sm:w-auto px-6 py-3 rounded-xl text-sm font-semibold transition-opacity hover:opacity-90"
                  style={{
                    backgroundColor: 'var(--green-primary)',
                    color: '#000',
                  }}
                >
                  Generate actionable insights
                </button>
              ) : null}
            </div>
          )}

          <div
            className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-4 pt-3"
            style={{ borderTop: hasInsights || isGenerating ? '1px solid var(--glass-border)' : undefined }}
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
              {insights?.source === 'ai' && insights.model && !isGenerating ? (
                <p className="text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
                  Powered by {insights.model}
                  {insights.generated_at ? ` · ${new Date(insights.generated_at).toLocaleString('en-US', {
                    month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
                  })}` : ''}
                </p>
              ) : null}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
};

export default NewsActionableInsightsPanel;
