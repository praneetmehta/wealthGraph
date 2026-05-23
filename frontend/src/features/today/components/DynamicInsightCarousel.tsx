import React from 'react';
import { motion } from 'framer-motion';
import type { DynamicInsightCard } from '../utils/heuristicInsightRules';

interface InsightCardProps {
  card: DynamicInsightCard;
}

const InsightCard: React.FC<InsightCardProps> = ({ card }) => (
  <div className="finance-card p-4 h-full min-h-[120px] flex flex-col">
    <span
      className="text-[10px] font-bold uppercase tracking-wider mb-2 block"
      style={{ color: card.color }}
    >
      Portfolio fact
    </span>
    <p className="text-sm font-semibold leading-snug mb-1.5" style={{ color: 'var(--text-primary)' }}>
      {card.title}
    </p>
    <p className="text-xs leading-relaxed flex-1" style={{ color: 'var(--text-secondary)' }}>
      {card.detail}
    </p>
  </div>
);

interface DynamicInsightCarouselProps {
  cards: DynamicInsightCard[];
  poolSize?: number;
  title?: string;
}

const DynamicInsightCarousel: React.FC<DynamicInsightCarouselProps> = ({
  cards,
  poolSize = 0,
  title = 'Portfolio insights',
}) => (
  <div className="space-y-2 h-full">
    <div className="flex items-center justify-between gap-2">
      <p
        className="text-[11px] font-semibold uppercase tracking-widest"
        style={{ color: 'var(--nav-inactive-icon)' }}
      >
        {title}
      </p>
      {poolSize > 0 ? (
        <p className="text-[10px]" style={{ color: 'var(--text-dimmed)' }}>
          {poolSize} facts · one updates every 20s
        </p>
      ) : null}
    </div>
    <div className="grid grid-cols-2 lg:grid-cols-3 gap-3">
      {cards.map((card) => (
        <motion.div
          key={card.id}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, ease: 'easeInOut' }}
          className="min-h-[120px]"
        >
          <InsightCard card={card} />
        </motion.div>
      ))}
    </div>
  </div>
);

export default DynamicInsightCarousel;
