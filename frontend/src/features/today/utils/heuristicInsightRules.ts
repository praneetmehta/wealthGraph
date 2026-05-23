import type { BriefItemKind } from '@features/analytics/services/aiInsightsService';
import type { TodayStatsContext } from './buildTodayStatsContext';
import { formatMoney, formatPct } from './buildTodayStatsContext';

export type InsightCardKind = 'heuristic' | 'ai';

export interface DynamicInsightCard {
  id: string;
  kind: InsightCardKind;
  title: string;
  detail: string;
  color: string;
  aiKind?: BriefItemKind;
}

type HeuristicRule = (ctx: TodayStatsContext) => DynamicInsightCard | null;

const rules: HeuristicRule[] = [
  (ctx) => ctx.topModule ? {
    id: 'top-module-pct',
    kind: 'heuristic',
    title: `${ctx.topModule.label} allocation`,
    detail: `${formatPct(ctx.topModule.pct)} of assets sit in your largest category.`,
    color: '#7aaad4',
  } : null,

  (ctx) => ctx.modules.length >= 3 ? {
    id: 'top3-module-pct',
    kind: 'heuristic',
    title: 'Top 3 categories',
    detail: `${formatPct(ctx.top3ModulePct)} of the book is in ${ctx.modules.slice(0, 3).map((m) => m.label).join(', ')}.`,
    color: '#52c07a',
  } : null,

  (ctx) => ctx.investmentGain !== 0 && ctx.modules.length >= 3 ? {
    id: 'top3-module-gain-share',
    kind: 'heuristic',
    title: 'Category return mix',
    detail: `Top 3 categories drive ${formatPct(ctx.top3ModuleGainSharePct)} of total P&L (${formatMoney(ctx.top3ModuleGain, ctx.currency)}).`,
    color: '#d4a84a',
  } : null,

  (ctx) => ctx.largestHolding ? {
    id: 'largest-holding-pct',
    kind: 'heuristic',
    title: `${ctx.largestHolding.name} weight`,
    detail: `Your largest holding is ${formatPct(ctx.largestHolding.pct)} of gross assets.`,
    color: '#c084fc',
  } : null,

  (ctx) => ctx.holdings.length >= 3 ? {
    id: 'top3-holdings-pct',
    kind: 'heuristic',
    title: 'Top 3 concentration',
    detail: `${formatPct(ctx.top3HoldingsPct)} of value sits in your three largest positions.`,
    color: '#e8a838',
  } : null,

  (ctx) => ctx.investmentGain !== 0 && ctx.holdings.length >= 3 ? {
    id: 'top3-holdings-gain-share',
    kind: 'heuristic',
    title: 'Winners concentration',
    detail: `Top 3 names contribute ${formatPct(ctx.top3HoldingsGainSharePct)} of overall gains/losses.`,
    color: '#52c07a',
  } : null,

  (ctx) => ctx.diversificationScore > 0 ? {
    id: 'diversification-score',
    kind: 'heuristic',
    title: 'Diversification score',
    detail: `Module spread scores ${Math.round(ctx.diversificationScore)}/100 on the Herfindahl index.`,
    color: '#7aaad4',
  } : null,

  (ctx) => ctx.periodReturnPct != null ? {
    id: 'period-return',
    kind: 'heuristic',
    title: 'Period return',
    detail: `Snapshots show ${ctx.periodReturnPct >= 0 ? '+' : ''}${formatPct(ctx.periodReturnPct)} over the tracked window.`,
    color: ctx.periodReturnPct >= 0 ? '#52c07a' : '#c87878',
  } : null,

  (ctx) => ctx.maxDrawdownPct != null ? {
    id: 'max-drawdown',
    kind: 'heuristic',
    title: 'Max drawdown',
    detail: `Peak-to-trough drawdown reached ${formatPct(ctx.maxDrawdownPct)} across saved snapshots.`,
    color: '#c87878',
  } : null,

  (ctx) => ctx.volatilityPct != null ? {
    id: 'volatility',
    kind: 'heuristic',
    title: 'Snapshot volatility',
    detail: `Net-worth volatility is ${formatPct(ctx.volatilityPct)} between snapshots.`,
    color: '#d4a84a',
  } : null,

  (ctx) => ctx.totalUnrealisedGain !== 0 ? {
    id: 'unrealised-pct-nw',
    kind: 'heuristic',
    title: 'Unrealised P&L',
    detail: `Open positions are ${formatMoney(ctx.totalUnrealisedGain, ctx.currency)} (${formatPct(ctx.unrealisedToInvestedPct)} of cost basis).`,
    color: ctx.totalUnrealisedGain >= 0 ? '#52c07a' : '#c87878',
  } : null,

  (ctx) => ctx.totalRealisedGain !== 0 ? {
    id: 'realised-gain',
    kind: 'heuristic',
    title: 'Realised gains',
    detail: `Locked-in P&L totals ${formatMoney(ctx.totalRealisedGain, ctx.currency)} so far.`,
    color: '#7aaad4',
  } : null,

  (ctx) => ctx.grossAssets > 0 ? {
    id: 'liquid-vs-invested',
    kind: 'heuristic',
    title: 'Cash vs invested',
    detail: `${formatPct(ctx.liquidPct)} liquid · ${formatPct(ctx.investedPct)} in market/alternative modules.`,
    color: '#5bc0de',
  } : null,

  (ctx) => ctx.moduleCount > 0 ? {
    id: 'module-count',
    kind: 'heuristic',
    title: 'Asset modules',
    detail: `Portfolio spans ${ctx.moduleCount} module type${ctx.moduleCount === 1 ? '' : 's'} across ${ctx.assetCount} holdings.`,
    color: '#818cf8',
  } : null,

  (ctx) => ctx.bestPerformer && ctx.bestPerformer.gainPct > 0 ? {
    id: 'best-performer',
    kind: 'heuristic',
    title: `Leader: ${ctx.bestPerformer.name}`,
    detail: `Best performer is up ${formatPct(ctx.bestPerformer.gainPct)} on cost basis.`,
    color: '#52c07a',
  } : null,

  (ctx) => ctx.worstPerformer && ctx.worstPerformer.gainPct < 0 ? {
    id: 'worst-performer',
    kind: 'heuristic',
    title: `Laggard: ${ctx.worstPerformer.name}`,
    detail: `Weakest position is ${formatPct(ctx.worstPerformer.gainPct)} vs invested capital.`,
    color: '#c87878',
  } : null,

  (ctx) => ctx.holdings.length > 0 ? {
    id: 'holdings-in-profit',
    kind: 'heuristic',
    title: 'Green positions',
    detail: `${formatPct(ctx.holdingsInProfitPct)} of holdings (${Math.round(ctx.holdingsInProfitPct / 100 * ctx.holdings.length)}/${ctx.holdings.length}) are in profit.`,
    color: '#52c07a',
  } : null,

  (ctx) => ctx.secondModule ? {
    id: 'second-module-pct',
    kind: 'heuristic',
    title: `${ctx.secondModule.label} slice`,
    detail: `${ctx.secondModule.label} represents ${formatPct(ctx.secondModule.pct)} of the portfolio.`,
    color: '#34d399',
  } : null,

  (ctx) => ctx.modules.length >= 2 ? {
    id: 'module-gap',
    kind: 'heuristic',
    title: 'Category gap',
    detail: `${ctx.topModule?.label} leads ${ctx.secondModule?.label} by ${formatPct(ctx.moduleGapPct)} of assets.`,
    color: '#d4a84a',
  } : null,

  (ctx) => ctx.snapshotCount > 0 ? {
    id: 'snapshot-count',
    kind: 'heuristic',
    title: 'Snapshot history',
    detail: `${ctx.snapshotCount} snapshot${ctx.snapshotCount === 1 ? '' : 's'} fuel drawdown and return metrics.`,
    color: '#94a3b8',
  } : null,

  (ctx) => ctx.netWorth > 0 ? {
    id: 'invested-to-nw',
    kind: 'heuristic',
    title: 'Capital deployed',
    detail: `${formatPct(ctx.investedToNetWorthPct)} of net worth (${formatMoney(ctx.investmentCostBasis, ctx.currency)}) is recorded cost basis.`,
    color: '#7aaad4',
  } : null,

  (ctx) => ctx.largestHolding && ctx.largestHolding.pct >= 35 ? {
    id: 'single-name-risk',
    kind: 'heuristic',
    title: 'Concentration flag',
    detail: `${ctx.largestHolding.name} alone is ${formatPct(ctx.largestHolding.pct)} — single-name risk is elevated.`,
    color: '#e06c6c',
  } : null,

  (ctx) => ctx.diversificationScore > 0 && ctx.diversificationScore < 45 ? {
    id: 'low-diversification',
    kind: 'heuristic',
    title: 'Spread is tight',
    detail: `Diversification at ${Math.round(ctx.diversificationScore)}/100 — modules look concentrated.`,
    color: '#e06c6c',
  } : null,

  (ctx) => ctx.diversificationScore >= 70 ? {
    id: 'high-diversification',
    kind: 'heuristic',
    title: 'Healthy spread',
    detail: `Score ${Math.round(ctx.diversificationScore)}/100 — allocation is well distributed across modules.`,
    color: '#52c07a',
  } : null,

  (ctx) => ctx.topModule && ctx.topModule.gain !== 0 && ctx.investmentGain !== 0 ? {
    id: 'top-module-gain',
    kind: 'heuristic',
    title: `${ctx.topModule.label} P&L`,
    detail: `${ctx.topModule.label} contributed ${formatMoney(ctx.topModule.gain, ctx.currency)} (${formatPct((ctx.topModule.gain / ctx.investmentGain) * 100)} of total).`,
    color: ctx.topModule.gain >= 0 ? '#52c07a' : '#c87878',
  } : null,

  (ctx) => ctx.holdings.length > 0 ? {
    id: 'avg-holding-gain',
    kind: 'heuristic',
    title: 'Average holding return',
    detail: `Mean position return is ${formatPct(ctx.avgHoldingGainPct)} vs cost basis.`,
    color: ctx.avgHoldingGainPct >= 0 ? '#52c07a' : '#c87878',
  } : null,

  (ctx) => ctx.investmentGain !== 0 ? {
    id: 'realised-share',
    kind: 'heuristic',
    title: 'Realised vs open',
    detail: `Realised gains are ${formatPct(ctx.realisedToTotalGainPct)} of total P&L; the rest is still unrealised.`,
    color: '#d4a84a',
  } : null,

  (ctx) => ctx.investmentReturnPct !== 0 ? {
    id: 'overall-gain-pct',
    kind: 'heuristic',
    title: 'Return on investment',
    detail: `ROI is ${ctx.investmentReturnPct >= 0 ? '+' : ''}${formatPct(ctx.investmentReturnPct)} on ${formatMoney(ctx.investmentCostBasis, ctx.currency)} cost basis (debt excluded).`,
    color: ctx.investmentReturnPct >= 0 ? '#52c07a' : '#c87878',
  } : null,

  (ctx) => ctx.holdingsInLossCount > 0 ? {
    id: 'underwater-count',
    kind: 'heuristic',
    title: 'Underwater names',
    detail: `${ctx.holdingsInLossCount} holding${ctx.holdingsInLossCount === 1 ? '' : 's'} still below cost basis.`,
    color: '#c87878',
  } : null,

  (ctx) => ctx.modules.length >= 2 && ctx.topModule ? {
    id: 'runner-up-module',
    kind: 'heuristic',
    title: 'Runner-up category',
    detail: `After ${ctx.topModule.label}, ${ctx.secondModule?.label ?? 'the next module'} holds ${formatPct(ctx.secondModule?.pct ?? 0)}.`,
    color: '#a87ec8',
  } : null,

  (ctx) => ctx.holdings.length >= 2 && ctx.largestHolding ? {
    id: 'top2-holdings-pct',
    kind: 'heuristic',
    title: 'Top two names',
    detail: `${ctx.largestHolding.name} + ${ctx.holdings[1].name} = ${formatPct(ctx.largestHolding.pct + ctx.holdings[1].pct)} of assets.`,
    color: '#e8a838',
  } : null,
];

export function collectHeuristicInsights(ctx: TodayStatsContext): DynamicInsightCard[] {
  return rules
    .map((rule) => rule(ctx))
    .filter((card): card is DynamicInsightCard => card !== null);
}

export function shuffleInsights<T>(items: T[]): T[] {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export function pickRandomSubset<T>(items: T[], count: number): T[] {
  if (items.length <= count) return [...items];
  return shuffleInsights(items).slice(0, count);
}

export function swapRandomInsight(
  visible: DynamicInsightCard[],
  pool: DynamicInsightCard[],
): DynamicInsightCard[] {
  if (pool.length <= visible.length) return visible;
  const next = [...visible];
  const replaceIndex = Math.floor(Math.random() * next.length);
  const hidden = pool.filter((item) => !next.some((row) => row.id === item.id));
  if (hidden.length === 0) return visible;
  next[replaceIndex] = hidden[Math.floor(Math.random() * hidden.length)];
  return next;
}
