export const dailyBriefQueryKeys = {
  brief: (currency: string) => ['ai', 'daily-brief', currency] as const,
  models: () => ['ai', 'models'] as const,
};
