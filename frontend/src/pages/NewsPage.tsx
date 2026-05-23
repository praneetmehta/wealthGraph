import React, { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { Newspaper, RefreshCw } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import NewsCategoryTabs from '@features/news/components/NewsCategoryTabs';
import NewsArticleGrid from '@features/news/components/NewsArticleGrid';
import NewsActionableInsightsPanel from '@features/news/components/NewsActionableInsightsPanel';
import { newsQueryKeys, useNewsFeed, useNewsOverview } from '@features/news/hooks/useNewsFeed';
import { useNewsInsights } from '@features/news/hooks/useNewsInsights';
import { newsService } from '@features/news/services/newsService';

const NewsPage: React.FC = () => {
  const queryClient = useQueryClient();
  const { data: overview, isLoading: overviewLoading } = useNewsOverview();
  const [activeCategoryId, setActiveCategoryId] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const categoryId = activeCategoryId ?? overview?.default_category_id ?? 'stocks';
  const { data: feed, isLoading: feedLoading, isFetching } = useNewsFeed(
    categoryId,
    Boolean(overview),
  );

  const {
    insights,
    isGenerating,
    isLoadingCache,
    progress,
    generateError,
    generateInsights,
    dailyBriefModel,
    selectModel,
    modelOptions,
    modelMismatch,
  } = useNewsInsights(categoryId);

  const activeCategory = useMemo(
    () => overview?.categories.find((category) => category.id === categoryId)
      ?? feed?.category,
    [overview, categoryId, feed?.category],
  );

  const handleRefresh = async () => {
    setIsRefreshing(true);
    try {
      const fresh = await newsService.getFeed(categoryId, true);
      queryClient.setQueryData(newsQueryKeys.feed(categoryId), fresh);
    } finally {
      setIsRefreshing(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3 }}
      className="max-w-6xl mx-auto"
    >
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Newspaper className="w-5 h-5" style={{ color: '#7aaad4' }} />
            <h1 className="text-3xl lg:text-4xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
              Newsroom
            </h1>
          </div>
          <p className="text-sm leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
            Headlines by asset class with AI insights tied to your holdings — refreshed every 30 minutes.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleRefresh()}
          disabled={isRefreshing || isFetching}
          className="flex items-center gap-2 text-sm font-semibold px-4 py-2 rounded-full transition-all disabled:opacity-40 hover:brightness-110"
          style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
        >
          <RefreshCw className={`w-4 h-4 ${isRefreshing || isFetching ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {overviewLoading || !overview ? (
        <div className="finance-card p-4 h-12 shimmer mb-4" />
      ) : (
        <div className="mb-4">
          <NewsCategoryTabs
            categories={overview.categories}
            activeId={categoryId}
            onChange={setActiveCategoryId}
          />
        </div>
      )}

      {activeCategory ? (
        <>
          <NewsActionableInsightsPanel
            categoryId={categoryId}
            categoryLabel={activeCategory.label}
            insights={insights}
            isGenerating={isGenerating}
            isLoadingCache={isLoadingCache}
            progress={progress}
            generateError={generateError}
            dailyBriefModel={dailyBriefModel}
            modelOptions={modelOptions}
            modelMismatch={modelMismatch}
            onSelectModel={selectModel}
            onGenerate={() => void generateInsights()}
          />

          <p className="text-xs mb-4 leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
            {feed?.holdings_queried?.length
              ? `Headlines for ${feed.holdings_queried.join(', ')}`
              : activeCategory.description}
            {feed?.fetched_at ? (
              <span style={{ color: 'var(--text-dimmed)' }}>
                {' '}· Updated {new Date(feed.fetched_at).toLocaleTimeString('en-US', {
                  hour: 'numeric',
                  minute: '2-digit',
                })}
              </span>
            ) : null}
          </p>
        </>
      ) : null}

      {activeCategory ? (
        <NewsArticleGrid
          articles={feed?.articles ?? []}
          category={activeCategory}
          isLoading={feedLoading && !feed}
          holdingsQueried={feed?.holdings_queried ?? []}
        />
      ) : (
        <div className="finance-card p-8 h-40 shimmer" />
      )}
    </motion.div>
  );
};

export default NewsPage;
