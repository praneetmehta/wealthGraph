export const newsInsightsQueryKeys = {
  all: ['newsInsights'] as const,
  insights: (categoryId: string, currency: string) =>
    [...newsInsightsQueryKeys.all, categoryId, currency] as const,
};
