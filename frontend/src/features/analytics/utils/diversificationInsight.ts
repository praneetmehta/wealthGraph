import type { AssetPnLItem } from '../services/analyticsService';

export interface DiversificationInsight {
  score: number;
  label: string;
  summary: string;
  bullets: string[];
  color: string;
}

export function diversificationScoreColor(score: number): string {
  if (score >= 70) return '#52c07a';
  if (score >= 45) return '#d4a84a';
  return '#c87878';
}

function labelForScore(score: number): string {
  if (score >= 70) return 'Well diversified';
  if (score >= 45) return 'Moderate spread';
  if (score > 0) return 'Concentrated';
  return 'No holdings';
}

export function computeDiversificationInsight(
  score: number,
  assets: AssetPnLItem[],
): DiversificationInsight {
  const color = diversificationScoreColor(score);

  if (assets.length === 0) {
    return {
      score: 0,
      label: 'No holdings',
      summary: 'Add assets across multiple modules to measure allocation spread.',
      bullets: ['Track stocks, cash, crypto, or property to build a diversification score.'],
      color,
    };
  }

  const positiveAssets = assets.filter((asset) => asset.current_value > 0);
  const gross = positiveAssets.reduce((sum, asset) => sum + asset.current_value, 0);
  const ranked = [...positiveAssets].sort((a, b) => b.current_value - a.current_value);
  const top = ranked[0];
  const topPct = gross > 0 ? Math.round((top.current_value / gross) * 1000) / 10 : 0;
  const moduleTypes = new Set(
    positiveAssets.map((asset) => asset.allocation_category ?? asset.module_type),
  );

  const bullets: string[] = [
    `Largest position: ${top.friendly_name} (${topPct}% of assets).`,
  ];

  if (moduleTypes.size <= 1) {
    bullets.push('All value sits in one asset module — add another type to reduce concentration.');
  } else if (moduleTypes.size === 2) {
    bullets.push('Only two asset modules represented — a third uncorrelated type would widen spread.');
  } else {
    bullets.push(`${moduleTypes.size} asset modules represented — review weights against your targets.`);
  }

  if (topPct >= 40) {
    bullets.push(`${top.friendly_name} dominates the book; trimming would lower single-name risk.`);
  }

  const label = labelForScore(score);
  const summary =
    score >= 70
      ? 'Module mix is reasonably spread using the Herfindahl-based diversification score.'
      : score >= 45
        ? 'Allocation spread is moderate — concentration in top modules or holdings may be elevated.'
        : 'Holdings are concentrated in few modules or positions relative to total assets.';

  return { score, label, summary, bullets: bullets.slice(0, 4), color };
}
