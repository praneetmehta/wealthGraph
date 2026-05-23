import React from 'react';

export interface AiGenerationProgress {
  type: 'progress';
  phase: 'preparing' | 'thinking' | 'generating' | 'parsing' | 'caching' | 'cached' | 'complete';
  progress: number;
  message: string;
  estimated?: boolean;
  chars?: number;
  approx_tokens?: number;
}

interface AiModelProgressProps {
  progress: AiGenerationProgress | null;
  className?: string;
}

const AiModelProgress: React.FC<AiModelProgressProps> = ({ progress, className = '' }) => {
  if (!progress) return null;

  const pct = Math.max(0, Math.min(100, progress.progress));

  return (
    <div className={`finance-card p-4 ${className}`.trim()}>
      <div className="flex items-center justify-between gap-3 mb-2">
        <p className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
          {progress.message}
        </p>
        <span className="text-xs tabular font-semibold" style={{ color: 'var(--text-primary)' }}>
          {pct}%
        </span>
      </div>
      <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--bg-input)' }}>
        <div
          className="h-full rounded-full transition-all duration-300 ease-out"
          style={{
            width: `${pct}%`,
            backgroundColor: progress.phase === 'generating' ? '#c084fc' : 'var(--green-primary)',
          }}
        />
      </div>
      {progress.estimated && (
        <p className="text-[10px] mt-2 leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
          Estimated from model output
          {progress.approx_tokens != null ? ` · ~${progress.approx_tokens} tokens` : ''}
          — exact time depends on your GPU.
        </p>
      )}
    </div>
  );
};

export default AiModelProgress;
