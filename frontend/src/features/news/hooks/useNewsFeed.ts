import { useQuery } from '@tanstack/react-query';
import { newsService } from '../services/newsService';

export const newsQueryKeys = {
  overview: ['news', 'overview'] as const,
  feed: (categoryId: string) => ['news', 'feed', categoryId] as const,
};

export function useNewsOverview() {
  return useQuery({
    queryKey: newsQueryKeys.overview,
    queryFn: () => newsService.getOverview(),
    staleTime: 60 * 60 * 1000,
  });
}

export function useNewsFeed(categoryId: string, enabled = true) {
  return useQuery({
    queryKey: newsQueryKeys.feed(categoryId),
    queryFn: () => newsService.getFeed(categoryId),
    enabled: Boolean(categoryId) && enabled,
    staleTime: 5 * 60 * 1000,
  });
}
