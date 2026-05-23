import React from 'react';
import { Check, Loader2 } from 'lucide-react';
import type { ChatOpenProgress } from '../services/portfolioChatService';
import ChatMarkdownContent from './ChatMarkdownContent';

const OPEN_PHASES = [
  { id: 'portfolio', label: 'Portfolio' },
  { id: 'model', label: 'Model' },
  { id: 'warming', label: 'Load' },
  { id: 'greeting', label: 'Greet' },
] as const;

function phaseIndex(phase: string): number {
  const idx = OPEN_PHASES.findIndex((p) => p.id === phase);
  return idx >= 0 ? idx : 0;
}

interface ChatOpenProgressPanelProps {
  progress: ChatOpenProgress | null;
  openingPreview?: string;
}

const ChatOpenProgressPanel: React.FC<ChatOpenProgressPanelProps> = ({
  progress,
  openingPreview,
}) => {
  if (!progress) return null;

  const pct = Math.max(0, Math.min(100, progress.progress));
  const activeIdx = phaseIndex(progress.phase);

  return (
    <div className="py-4 px-1 space-y-4">
      <div className="flex items-center justify-center gap-1.5">
        {OPEN_PHASES.map((phase, index) => {
          const done = index < activeIdx;
          const active = index === activeIdx;
          return (
            <React.Fragment key={phase.id}>
              <div className="flex flex-col items-center gap-1 min-w-[52px]">
                <div
                  className={`w-7 h-7 rounded-full flex items-center justify-center border transition-colors ${
                    done
                      ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                      : active
                        ? 'bg-violet-500/20 border-violet-400/50 text-violet-200'
                        : 'bg-neutral-900 border-white/10 text-neutral-600'
                  }`}
                >
                  {done ? (
                    <Check className="w-3.5 h-3.5" />
                  ) : active ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <span className="text-[10px] font-medium">{index + 1}</span>
                  )}
                </div>
                <span className={`text-[9px] uppercase tracking-wide ${active ? 'text-violet-300' : 'text-neutral-600'}`}>
                  {phase.label}
                </span>
              </div>
              {index < OPEN_PHASES.length - 1 && (
                <div className={`h-px w-4 mb-4 ${done ? 'bg-emerald-500/40' : 'bg-white/10'}`} />
              )}
            </React.Fragment>
          );
        })}
      </div>

      <div>
        <div className="h-1.5 rounded-full bg-white/[0.08] overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-violet-500 to-teal-400 transition-all duration-500 ease-out"
            style={{ width: `${Math.max(6, pct)}%` }}
          />
        </div>
        <p className="text-xs text-neutral-300 mt-2.5 text-center leading-relaxed">
          {progress.message}
        </p>
        {progress.highlight && (
          <p className="text-[10px] text-violet-300/80 text-center mt-1 truncate">
            Focus: {progress.highlight}
          </p>
        )}
      </div>

      {openingPreview && (
        <div className="rounded-xl border border-white/[0.06] bg-neutral-950/50 px-3 py-2.5 max-h-28 overflow-y-auto">
          <ChatMarkdownContent content={openingPreview} variant="preview" />
          <span className="inline-block w-1.5 h-3.5 ml-0.5 bg-violet-400/80 animate-pulse align-middle" />
        </div>
      )}
    </div>
  );
};

export default ChatOpenProgressPanel;
