import React, { useState } from 'react';
import { ArrowUpRight, Newspaper } from 'lucide-react';
import type { NewsArticle, NewsCategory } from '../services/newsService';

interface NewsArticleGridProps {
  articles: NewsArticle[];
  category: NewsCategory;
  isLoading?: boolean;
  holdingsQueried?: string[];
}

function formatPublishedAt(value: string | null): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}

function ArticleThumbnail({
  article,
  category,
}: {
  article: NewsArticle;
  category: NewsCategory;
}) {
  const [failed, setFailed] = useState(false);
  const showImage = Boolean(article.thumbnail_url) && !failed;

  if (showImage && article.thumbnail_url) {
    return (
      <div className="relative aspect-[16/10] overflow-hidden">
        <img
          src={article.thumbnail_url}
          alt=""
          loading="lazy"
          decoding="async"
          onError={() => setFailed(true)}
          className="absolute inset-0 w-full h-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
        />
        <div
          className="absolute inset-0 opacity-30"
          style={{
            background: `linear-gradient(to top, color-mix(in srgb, ${category.color} 55%, #000), transparent 55%)`,
          }}
        />
      </div>
    );
  }

  return (
    <div
      className="relative aspect-[16/10] overflow-hidden flex items-end p-4"
      style={{
        background: `linear-gradient(135deg, color-mix(in srgb, ${category.color} 28%, var(--bg-input)), var(--bg-elevated))`,
      }}
    >
      <div
        className="absolute inset-0 opacity-[0.12]"
        style={{
          backgroundImage: 'radial-gradient(circle at 20% 20%, white 0, transparent 45%), radial-gradient(circle at 80% 0%, white 0, transparent 35%)',
        }}
      />
      <Newspaper
        className="absolute top-4 right-4 w-8 h-8 opacity-20"
        style={{ color: category.color }}
      />
      <span
        className="relative text-[10px] font-bold uppercase tracking-widest"
        style={{ color: category.color }}
      >
        {category.label}
      </span>
    </div>
  );
}

const NewsArticleGrid: React.FC<NewsArticleGridProps> = ({
  articles,
  category,
  isLoading,
  holdingsQueried = [],
}) => {
  if (isLoading) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {Array.from({ length: 6 }).map((_, index) => (
          <div key={index} className="finance-card overflow-hidden">
            <div className="aspect-[16/10] shimmer" />
            <div className="p-4 space-y-2">
              <div className="h-4 w-4/5 shimmer rounded" />
              <div className="h-3 w-2/5 shimmer rounded" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (articles.length === 0) {
    return (
      <div className="finance-card p-10 text-center">
        <Newspaper className="w-8 h-8 mx-auto mb-3 opacity-40" style={{ color: category.color }} />
        <p className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
          {holdingsQueried.length === 0
            ? `No ${category.label.toLowerCase()} holdings yet`
            : 'No matching headlines'}
        </p>
        <p className="text-xs mt-2 max-w-md mx-auto leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
          {holdingsQueried.length === 0
            ? `Add ${category.label.toLowerCase()} assets in Wealth to get news tailored to your portfolio.`
            : `Nothing recent matched ${holdingsQueried.join(', ')}. Try refreshing or check back later.`}
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
      {articles.map((article) => (
        <a
          key={article.id}
          href={article.url}
          target="_blank"
          rel="noopener noreferrer"
          className="finance-card analytics-link-card overflow-hidden flex flex-col group h-full"
        >
          <ArticleThumbnail article={article} category={category} />
          <div className="p-4 flex flex-col flex-1 gap-2">
            <div className="flex items-start justify-between gap-2">
              <p
                className="text-sm font-semibold leading-snug line-clamp-3 group-hover:underline underline-offset-2"
                style={{ color: 'var(--text-primary)' }}
              >
                {article.title}
              </p>
              <ArrowUpRight
                className="w-4 h-4 shrink-0 opacity-30 group-hover:opacity-80 transition-opacity mt-0.5"
                style={{ color: category.color }}
              />
            </div>
            {article.summary ? (
              <p className="text-xs leading-relaxed line-clamp-2" style={{ color: 'var(--text-secondary)' }}>
                {article.summary}
              </p>
            ) : null}
            <p className="text-[11px] mt-auto pt-1" style={{ color: 'var(--text-dimmed)' }}>
              {[article.source, formatPublishedAt(article.published_at)].filter(Boolean).join(' · ')}
            </p>
          </div>
        </a>
      ))}
    </div>
  );
};

export default NewsArticleGrid;
