import React from 'react';
import { motion } from 'framer-motion';
import {
  Loader2,
  MessageCircle,
  Power,
  PowerOff,
  RotateCcw,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import usePortfolioChat from '../hooks/usePortfolioChat';
import ChatOpenProgressPanel from './ChatOpenProgressPanel';
import ChatMarkdownContent from './ChatMarkdownContent';
import { DAILY_BRIEF_MODEL_OPTIONS } from '@store/useAiModelStore';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import { PRIVACY_MASK } from '@/utils/privacyDisplay';

const PortfolioChatPanel: React.FC = () => {
  const {
    isPanelOpen,
    openPanel,
    closePanel,
    loadModel,
    unloadModel,
    modelLoadState,
    session,
    messages,
    draft,
    setDraft,
    isOpening,
    openProgress,
    openingPreview,
    isStreaming,
    error,
    sendMessage,
    resetChat,
    selectedModel,
  } = usePortfolioChat();

  const scrollRef = React.useRef<HTMLDivElement>(null);

  const modelLabel = DAILY_BRIEF_MODEL_OPTIONS.find((o) => o.id === selectedModel)?.label
    ?? session?.model
    ?? selectedModel;

  React.useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, isStreaming, openingPreview, isPanelOpen]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendMessage();
  };

  const summary = session?.portfolio_summary;
  const netWorth = summary?.net_worth;
  const currency = summary?.currency ?? session?.currency ?? 'USD';
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const showProgress = isOpening && (openProgress != null || openingPreview.length > 0);
  const modelReady = modelLoadState === 'loaded';
  const modelBusy = modelLoadState === 'loading' || modelLoadState === 'unloading';
  const canSend = Boolean(session) && modelReady && !isOpening && !isStreaming;

  const modelStatusLabel = modelLoadState === 'loaded'
    ? 'Model loaded'
    : modelLoadState === 'loading'
      ? 'Loading model…'
      : modelLoadState === 'unloading'
        ? 'Unloading model…'
        : 'Model unloaded';

  if (!isPanelOpen) {
    return (
      <div className="mt-auto lg:max-w-2xl w-full">
        <button
          type="button"
          onClick={() => void openPanel()}
          className="w-full flex items-center gap-3 px-4 py-3.5 rounded-2xl text-left transition-colors hover:bg-white/[0.03]"
          style={{ backgroundColor: 'var(--bg-elevated)' }}
        >
          <MessageCircle className="w-4 h-4 text-violet-400 shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-sm text-white font-medium">Portfolio AI</p>
            <p className="text-xs text-neutral-500 truncate">
              Open chat · {modelLabel} loads when you start
            </p>
          </div>
          <Sparkles className="w-4 h-4 text-violet-400/70 shrink-0" />
        </button>
        <p className="text-[10px] text-neutral-700 text-center mt-2.5 tracking-widest uppercase">
          {modelLabel} · portfolio-aware · not financial advice
        </p>
      </div>
    );
  }

  return (
    <div className="mt-auto lg:max-w-2xl w-full">
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl border border-white/[0.08] overflow-hidden flex flex-col max-h-[min(52vh,420px)]"
        style={{ backgroundColor: 'var(--bg-elevated)' }}
      >
        <div className="flex items-center justify-between px-4 py-2.5 border-b border-white/[0.06] gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <Sparkles className="w-4 h-4 text-violet-400 shrink-0" />
            <div className="min-w-0">
              <p className="text-xs font-medium text-white truncate">Portfolio AI</p>
              <p className="text-[10px] text-neutral-500 truncate flex items-center gap-1.5">
                <span
                  className={`inline-block w-1.5 h-1.5 rounded-full shrink-0 ${
                    modelReady ? 'bg-emerald-400' : modelBusy ? 'bg-amber-400 animate-pulse' : 'bg-neutral-600'
                  }`}
                  aria-hidden
                />
                {modelStatusLabel}
                {netWorth != null
                  ? (privacyMode ? ` · ${PRIVACY_MASK}` : ` · ${netWorth.toLocaleString()} ${currency}`)
                  : ''}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1 shrink-0">
            {modelReady ? (
              <button
                type="button"
                onClick={() => void unloadModel()}
                disabled={modelBusy || isStreaming}
                className="flex items-center gap-1 px-2 py-1 rounded-lg text-[10px] text-neutral-400 hover:text-white hover:bg-white/10 disabled:opacity-40"
                title="Unload model from memory"
              >
                <PowerOff className="w-3 h-3" />
                Unload
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void loadModel(true)}
                disabled={modelBusy || isOpening}
                className="flex items-center gap-1 px-2 py-1 rounded-lg text-[10px] text-violet-300 hover:text-white hover:bg-white/10 disabled:opacity-40"
                title="Load model into memory"
              >
                {modelLoadState === 'loading' ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : (
                  <Power className="w-3 h-3" />
                )}
                Load
              </button>
            )}
            <button
              type="button"
              onClick={() => void resetChat()}
              disabled={isOpening}
              className="p-1.5 rounded-lg text-neutral-500 hover:text-white hover:bg-white/10 disabled:opacity-40"
              title="New conversation"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => void closePanel()}
              disabled={modelBusy}
              className="p-1.5 rounded-lg text-neutral-500 hover:text-white hover:bg-white/10 disabled:opacity-40"
              title="Close chat"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-3 space-y-3 min-h-[120px]">
          {showProgress ? (
            <ChatOpenProgressPanel
              progress={openProgress}
              openingPreview={openingPreview}
            />
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                    msg.role === 'user'
                      ? 'bg-white text-black rounded-br-md whitespace-pre-wrap'
                      : 'bg-neutral-900/80 text-neutral-100 border border-white/[0.06] rounded-bl-md'
                  }`}
                >
                  {msg.role === 'assistant' && msg.content ? (
                    <ChatMarkdownContent content={msg.content} />
                  ) : msg.content || (isStreaming && msg.role === 'assistant' ? (
                    <span className="inline-flex items-center gap-1.5 text-neutral-500">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      Thinking…
                    </span>
                  ) : null)}
                </div>
              </div>
            ))
          )}
        </div>

        {error && (
          <p className="text-xs text-red-400 px-4 pb-1">{error}</p>
        )}

        {!modelReady && !showProgress && (
          <p className="text-[10px] text-neutral-500 px-4 pb-2">
            Load the model to send messages.
          </p>
        )}

        <form onSubmit={handleSubmit} className="border-t border-white/[0.06]">
          <div className="flex items-center gap-3 px-4 py-3">
            <input
              type="text"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={
                isOpening
                  ? (openProgress?.message ?? 'Preparing your portfolio advisor…')
                  : modelReady
                    ? 'Ask about allocation, risk, rebalancing…'
                    : 'Load the model to chat…'
              }
              disabled={!canSend}
              className="flex-1 bg-transparent text-sm text-white placeholder:text-neutral-600 outline-none disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!draft.trim() || !canSend}
              className="w-9 h-9 rounded-full flex items-center justify-center shrink-0 transition-all disabled:opacity-40"
              style={{
                backgroundColor: draft.trim() && canSend ? 'var(--green-primary)' : 'var(--pill-bg)',
                color: draft.trim() && canSend ? '#000' : 'var(--nav-inactive-icon)',
              }}
            >
              {isStreaming ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
            </button>
          </div>
        </form>
      </motion.div>

      <p className="text-[10px] text-neutral-700 text-center mt-2.5 tracking-widest uppercase">
        {modelLabel} · portfolio-aware · not financial advice
      </p>
    </div>
  );
};

export default PortfolioChatPanel;
