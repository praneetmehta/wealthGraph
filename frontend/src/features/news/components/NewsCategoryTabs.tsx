import React from 'react';
import type { NewsCategory } from '../services/newsService';

interface NewsCategoryTabsProps {
  categories: NewsCategory[];
  activeId: string;
  onChange: (categoryId: string) => void;
}

const NewsCategoryTabs: React.FC<NewsCategoryTabsProps> = ({
  categories,
  activeId,
  onChange,
}) => (
  <div className="flex gap-2 overflow-x-auto pb-1 -mx-1 px-1 scrollbar-none">
    {categories.map((category) => {
      const active = category.id === activeId;
      return (
        <button
          key={category.id}
          type="button"
          onClick={() => onChange(category.id)}
          className="shrink-0 px-3.5 py-2.5 rounded-xl text-left transition-all"
          style={{
            backgroundColor: active
              ? `color-mix(in srgb, ${category.color} 18%, var(--bg-input))`
              : 'var(--bg-input)',
            border: active
              ? `1px solid color-mix(in srgb, ${category.color} 50%, transparent)`
              : '1px solid color-mix(in srgb, var(--text-dimmed) 12%, transparent)',
            boxShadow: active ? `0 8px 24px color-mix(in srgb, ${category.color} 12%, transparent)` : undefined,
          }}
        >
          <span
            className="flex items-center gap-2 text-xs font-semibold whitespace-nowrap"
            style={{ color: active ? category.color : 'var(--text-primary)' }}
          >
            <span
              className="w-2 h-2 rounded-full shrink-0"
              style={{ backgroundColor: category.color, opacity: active ? 1 : 0.55 }}
            />
            {category.label}
          </span>
        </button>
      );
    })}
  </div>
);

export default NewsCategoryTabs;
