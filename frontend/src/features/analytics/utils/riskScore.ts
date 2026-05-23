import type { AnalyticsSummary } from '../services/analyticsService';

export interface RiskInsight {
  score: number;
  label: string;
  explanation: string;
  bullets: string[];
  color: string;
}

const RISK_LABELS: Record<number, string> = {
  1: 'Conservative',
  2: 'Cautious',
  3: 'Balanced',
  4: 'Growth',
  5: 'Aggressive',
};

interface RiskFactor {
  penalty: number;
  reason: string;
  bullet: string;
}

function expectedVolatility(appetite: number): number {
  return appetite * 4;
}

function expectedDrawdown(appetite: number): number {
  return appetite * 6;
}

function expectedDiversification(appetite: number): number {
  if (appetite <= 2) return 75;
  if (appetite === 3) return 60;
  return 45;
}

function buildExplanation(
  score: number,
  appetiteLabel: string,
  factors: RiskFactor[],
): string {
  if (score >= 80) {
    return `Portfolio volatility, drawdown, and allocation spread align with your ${appetiteLabel} risk appetite.`;
  }

  if (factors.length === 0) {
    return `Small gaps remain between snapshot metrics and your ${appetiteLabel} profile.`;
  }

  const topReasons = factors.slice(0, 2).map(f => f.reason);

  if (score >= 60) {
    return `Mostly aligned, but ${joinReasons(topReasons)}.`;
  }

  if (score >= 40) {
    return `Portfolio behavior is stretching your ${appetiteLabel} profile because ${joinReasons(topReasons)}.`;
  }

  return `This low score reflects ${joinReasons(topReasons)}.`;
}

function joinReasons(reasons: string[]): string {
  if (reasons.length === 1) return reasons[0];
  return `${reasons[0]} and ${reasons[1]}`;
}

function volatilityFactor(
  volatility: number,
  expectedVol: number,
  appetiteLabel: string,
): RiskFactor | null {
  const gap = Math.abs(volatility - expectedVol);
  if (gap <= 2) return null;

  const penalty = Math.min(25, gap * 1.5);
  const target = expectedVol.toFixed(0);

  if (volatility < expectedVol) {
    return {
      penalty,
      reason: `volatility is much lower than the ~${target}% we'd expect for ${appetiteLabel}`,
      bullet: `Volatility ${volatility.toFixed(1)}% vs ~${target}% target — portfolio has been steadier than your profile suggests`,
    };
  }

  return {
    penalty,
    reason: `volatility exceeds the ~${target}% typical for ${appetiteLabel}`,
    bullet: `Volatility ${volatility.toFixed(1)}% vs ~${target}% target — swings are larger than your profile suggests`,
  };
}

function drawdownFactor(
  drawdown: number,
  expectedDrawdown: number,
  appetiteLabel: string,
): RiskFactor | null {
  const gap = Math.abs(drawdown - expectedDrawdown);
  if (gap <= 3) return null;

  const penalty = Math.min(20, gap * 1.2);
  const target = expectedDrawdown.toFixed(0);

  if (drawdown < expectedDrawdown) {
    return {
      penalty,
      reason: `max drawdown is far below the ~${target}% comfort band for ${appetiteLabel}`,
      bullet: `Max drawdown ${drawdown.toFixed(1)}% vs ~${target}% target — snapshots show limited downside so far`,
    };
  }

  return {
    penalty,
    reason: `max drawdown is higher than the ~${target}% we'd expect for ${appetiteLabel}`,
    bullet: `Max drawdown ${drawdown.toFixed(1)}% vs ~${target}% target — deeper dips than your profile suggests`,
  };
}

function diversificationFactor(
  diversification: number,
  expected: number,
  appetiteLabel: string,
): RiskFactor | null {
  const gap = Math.abs(diversification - expected);
  if (gap <= 10) return null;

  const penalty = Math.min(15, gap * 0.3);
  const target = expected.toFixed(0);

  if (diversification < expected) {
    return {
      penalty,
      reason: `allocation spread (${diversification}/100) is narrower than the ~${target} we'd expect for ${appetiteLabel}`,
      bullet: `Diversification ${diversification}/100 vs ~${target} target — holdings are more concentrated than ideal`,
    };
  }

  return {
    penalty,
    reason: `allocation is more spread out than typical for ${appetiteLabel}`,
    bullet: `Diversification ${diversification}/100 vs ~${target} target — unusually broad for this risk level`,
  };
}

/** Rule-based alignment score between portfolio metrics and onboarding preferences. */
export function computeRiskInsight(
  summary: AnalyticsSummary,
  preference: Record<string, unknown> | null | undefined,
): RiskInsight {
  const appetite = Number(preference?.risk_appetite ?? 3);
  const appetiteLabel = RISK_LABELS[appetite] ?? 'Balanced';

  const diversification = summary.diversification_score;
  const drawdown = summary.max_drawdown_pct ?? 0;
  const volatility = summary.volatility_pct ?? 0;
  const periodReturn = summary.period_return_pct;

  const expectedVol = expectedVolatility(appetite);
  const expectedDd = expectedDrawdown(appetite);
  const expectedDiv = expectedDiversification(appetite);

  const factors: RiskFactor[] = [
    volatilityFactor(volatility, expectedVol, appetiteLabel),
    drawdownFactor(drawdown, expectedDd, appetiteLabel),
    diversificationFactor(diversification, expectedDiv, appetiteLabel),
  ].filter((factor): factor is RiskFactor => factor !== null);

  let score = 70;
  for (const factor of factors) {
    score -= factor.penalty;
  }

  if (appetite <= 2 && diversification < 40) {
    factors.push({
      penalty: 10,
      reason: 'concentrated holdings are risky for a conservative profile',
      bullet: 'Heavy concentration — conservative profiles usually need broader allocation spread',
    });
    score -= 10;
  }

  if (appetite >= 4 && periodReturn !== null && periodReturn < 0) {
    factors.push({
      penalty: 8,
      reason: 'negative period return conflicts with a growth-oriented profile',
      bullet: `Period return ${periodReturn.toFixed(1)}% — growth profiles expect positive momentum over time`,
    });
    score -= 8;
  }

  factors.sort((a, b) => b.penalty - a.penalty);
  score = Math.max(0, Math.min(100, Math.round(score)));

  const label =
    score >= 80 ? 'Well Aligned' :
    score >= 60 ? 'Mostly Aligned' :
    score >= 40 ? 'Stretching' :
    'Misaligned';

  const color =
    score >= 80 ? '#52c07a' :
    score >= 60 ? '#7aaad4' :
    score >= 40 ? '#d4a84a' :
    '#c87878';

  const bullets: string[] = [
    `Profile: ${appetiteLabel} risk appetite`,
    ...factors.slice(0, 2).map(f => f.bullet),
  ];

  if (summary.snapshot_count > 0 && summary.snapshot_count < 12) {
    bullets.push(
      `Only ${summary.snapshot_count} snapshots — longer history may reveal more volatility and refine this score`,
    );
  }

  return {
    score,
    label,
    explanation: buildExplanation(score, appetiteLabel, factors),
    bullets: bullets.slice(0, 4),
    color,
  };
}
