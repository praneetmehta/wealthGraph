import { useEffect, useMemo, useRef, useState } from 'react';
import type { DynamicInsightCard } from '../utils/heuristicInsightRules';
import {
  collectHeuristicInsights,
  pickRandomSubset,
} from '../utils/heuristicInsightRules';
import type { TodayStatsContext } from '../utils/buildTodayStatsContext';

/** Time a card stays visible before one slot rotates out. */
const ROTATE_MS = 20_000;

function rotateOneSlot(
  visible: DynamicInsightCard[],
  pool: DynamicInsightCard[],
  slotIndex: number,
): DynamicInsightCard[] {
  if (pool.length <= visible.length) return visible;

  const hidden = pool.filter((item) => !visible.some((row) => row.id === item.id));
  if (hidden.length === 0) return visible;

  const slot = slotIndex % visible.length;
  const replacement = hidden[slotIndex % hidden.length];
  const next = [...visible];
  next[slot] = replacement;
  return next;
}

export function useRotatingTodayInsights(
  stats: TodayStatsContext | null,
  heuristicTarget: number,
) {
  const pool = useMemo(
    () => (stats ? collectHeuristicInsights(stats) : []),
    [stats],
  );

  const poolFingerprint = useMemo(
    () => pool.map((card) => card.id).sort().join('|'),
    [pool],
  );

  const [heuristicVisible, setHeuristicVisible] = useState<DynamicInsightCard[]>([]);
  const slotCursor = useRef(0);

  useEffect(() => {
    slotCursor.current = 0;
    if (pool.length === 0) {
      setHeuristicVisible([]);
      return;
    }
    setHeuristicVisible(pickRandomSubset(pool, Math.min(heuristicTarget, pool.length)));
  }, [poolFingerprint, heuristicTarget, pool.length]);

  useEffect(() => {
    if (pool.length <= heuristicTarget || heuristicVisible.length === 0) return undefined;

    const timer = window.setInterval(() => {
      if (document.hidden) return;
      setHeuristicVisible((current) => {
        if (current.length === 0) return current;
        const next = rotateOneSlot(current, pool, slotCursor.current);
        slotCursor.current += 1;
        return next;
      });
    }, ROTATE_MS);

    return () => window.clearInterval(timer);
  }, [pool, poolFingerprint, heuristicTarget, heuristicVisible.length]);

  return {
    heuristicCards: heuristicVisible,
    heuristicPoolSize: pool.length,
  };
}
