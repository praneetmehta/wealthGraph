import { create } from 'zustand';

export type DailyBriefModelTier = 'fastest' | 'balanced' | 'smartest';

export const DAILY_BRIEF_MODEL_TIER_LABELS: Record<DailyBriefModelTier, string> = {
  fastest: 'Fastest',
  balanced: 'Balanced',
  smartest: 'Smartest',
};

export const DAILY_BRIEF_MODEL_OPTIONS = [
  { id: 'phi4-mini-reasoning:3.8b', label: 'Phi-4 Mini Reasoning 3.8B', tier: 'fastest' as const },
  { id: 'gemma4:e4b', label: 'Gemma 4 E4B', tier: 'balanced' as const },
  { id: 'qwen3.5:9b', label: 'Qwen 3.5 9B', tier: 'smartest' as const },
] as const;

export const DAILY_BRIEF_MODEL_TIER_BY_ID = Object.fromEntries(
  DAILY_BRIEF_MODEL_OPTIONS.map((option) => [option.id, option.tier]),
) as Record<string, DailyBriefModelTier>;

const STORAGE_KEY = 'wg.dailyBriefModel';
const DEFAULT_MODEL = DAILY_BRIEF_MODEL_OPTIONS.find((o) => o.tier === 'balanced')!.id;

function readStoredModel(): string {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored && DAILY_BRIEF_MODEL_OPTIONS.some((option) => option.id === stored)) {
      return stored;
    }
  } catch {
    // ignore storage errors
  }
  return DEFAULT_MODEL;
}

interface AiModelState {
  dailyBriefModel: string;
  setDailyBriefModel: (modelId: string) => void;
}

const useAiModelStore = create<AiModelState>((set) => ({
  dailyBriefModel: readStoredModel(),

  setDailyBriefModel: (modelId: string) => {
    const match = DAILY_BRIEF_MODEL_OPTIONS.find((option) => option.id === modelId);
    if (!match) return;
    try {
      localStorage.setItem(STORAGE_KEY, match.id);
    } catch {
      // ignore storage errors
    }
    set({ dailyBriefModel: match.id });
  },
}));

export default useAiModelStore;
