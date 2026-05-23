import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Customized,
  Line,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from 'recharts';
import { Pause, Play, RotateCcw } from 'lucide-react';
import { FlowCompactCurrency, FlowPercent, FLOW_LIVE } from '@components/shared/FlowNumber';
import PrivateAmount from '@components/shared/PrivateAmount';
import { createAxisDateFormatter, fmtValue } from '@features/analytics/utils/formatters';
import type {
  SimulationBenchmarkInfo,
  SimulationEventPoint,
  SimulationSeriesPoint,
  SimulationSummary,
} from '../services/simulationService';

const SPEEDS = [0.5, 1, 1.5, 2] as const;
const MS_PER_SEGMENT = 900;
const MAX_CHIP_TRAIL = 2;
const CHIP_ENTER_MS = 360;
const CHIP_EXIT_MS = 520;
const CHIP_PEAK_OPACITY = 0.68;

type Phase = 'idle' | 'playing' | 'complete';

interface SimulationChartProps {
  series: SimulationSeriesPoint[];
  events: SimulationEventPoint[];
  summary: SimulationSummary;
  benchmark: SimulationBenchmarkInfo;
  currency: string;
  method: string;
}

interface ChartRow {
  timestamp: string;
  portfolio_value: number;
  benchmark_value: number;
  eventIndex: number | null;
}

interface DisplayPoint {
  timestamp: string;
  xMs: number;
  portfolio_value: number;
  benchmark_value: number;
}

interface Playhead {
  data: DisplayPoint[];
  head: DisplayPoint;
  scaledIndex: number;
}

interface ActiveChip {
  eventIndex: number;
  shownAt: number;
  exitAt: number | null;
}

function pruneVisibleChips(chips: ActiveChip[], now: number): ActiveChip[] {
  return chips.filter(c => c.exitAt == null || now - c.exitAt < CHIP_EXIT_MS);
}

function pushActiveChip(chips: ActiveChip[], eventIndex: number, now: number): ActiveChip[] {
  const pruned = pruneVisibleChips(chips, now);
  const exiting = pruned.map(c => (c.exitAt == null ? { ...c, exitAt: now } : c));
  return [...exiting, { eventIndex, shownAt: now, exitAt: null }].slice(-MAX_CHIP_TRAIL);
}

interface TooltipAnchor {
  eventIndex: number;
  x: number;
  y: number;
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function lerpTimestamp(a: string, b: string, t: number): string {
  const ms = lerp(new Date(a).getTime(), new Date(b).getTime(), t);
  return new Date(ms).toISOString();
}

function toXMs(timestamp: string): number {
  return new Date(timestamp).getTime();
}

function enrichRow(row: ChartRow): DisplayPoint {
  return { ...row, xMs: toXMs(row.timestamp) };
}

function lerpXMs(a: string, b: string, t: number): number {
  return lerp(toXMs(a), toXMs(b), t);
}

function computePlayhead(rows: ChartRow[], globalT: number): Playhead {
  if (rows.length === 0) {
    const empty: DisplayPoint = { timestamp: '', xMs: 0, portfolio_value: 0, benchmark_value: 0 };
    return { data: [], head: empty, scaledIndex: 0 };
  }
  if (rows.length === 1) {
    const point = enrichRow(rows[0]);
    return { data: [point], head: point, scaledIndex: 0 };
  }

  const max = rows.length - 1;
  const scaled = Math.min(globalT * max, max);
  const fromIdx = Math.min(Math.floor(scaled), max - 1);
  const localT = scaled - fromIdx;
  const from = rows[fromIdx];
  const to = rows[Math.min(fromIdx + 1, max)];

  const head: DisplayPoint = {
    timestamp: lerpTimestamp(from.timestamp, to.timestamp, localT),
    xMs: lerpXMs(from.timestamp, to.timestamp, localT),
    portfolio_value: lerp(from.portfolio_value, to.portfolio_value, localT),
    benchmark_value: lerp(from.benchmark_value, to.benchmark_value, localT),
  };

  const data = localT > 0.0001
    ? [...rows.slice(0, fromIdx + 1).map(enrichRow), head]
    : rows.slice(0, fromIdx + 1).map(enrichRow);

  return { data: data.length ? data : [head], head, scaledIndex: scaled };
}

function computeLiveStats(
  head: DisplayPoint,
  globalT: number,
  maxIndex: number,
  phase: Phase,
  portfolioEventRows: { row: ChartRow; rowIndex: number }[],
  events: SimulationEventPoint[],
): {
  portfolioValue: number;
  benchmarkValue: number;
  portfolioReturnPct: number;
  benchmarkReturnPct: number;
  deltaPct: number;
  eventCount: number;
} {
  let invested = 0;
  let eventCount = 0;
  const scaled = globalT * maxIndex;
  const includeAll = phase === 'complete';

  portfolioEventRows.forEach(({ row, rowIndex }) => {
    if (row.eventIndex == null) return;
    const reached = includeAll || (rowIndex === 0
      ? globalT > 0.015
      : scaled >= rowIndex - 0.001);
    if (!reached) return;
    invested += events[row.eventIndex].buy_notional;
    eventCount += 1;
  });

  const hasProgress = eventCount > 0;
  const portfolioValue = hasProgress ? head.portfolio_value : 0;
  const benchmarkValue = hasProgress ? head.benchmark_value : 0;
  const portfolioReturnPct = invested > 0
    ? ((portfolioValue - invested) / invested) * 100
    : 0;
  const benchmarkReturnPct = invested > 0
    ? ((benchmarkValue - invested) / invested) * 100
    : 0;

  return {
    portfolioValue,
    benchmarkValue,
    portfolioReturnPct,
    benchmarkReturnPct,
    deltaPct: portfolioReturnPct - benchmarkReturnPct,
    eventCount,
  };
}

const PORTFOLIO_COLOR = '#52c07a';

interface EventChipProps {
  cx?: number;
  cy?: number;
  event: SimulationEventPoint;
  currency: string;
  ageMs: number;
  exitAgeMs: number | null;
}

function eventAccent(event: SimulationEventPoint): string {
  if (event.event_type === 'mixed') return '#9ca3af';
  if (event.event_type === 'buy') return PORTFOLIO_COLOR;
  return '#e06c6c';
}

interface EventTooltipCardProps {
  event: SimulationEventPoint;
  currency: string;
  benchmark: SimulationBenchmarkInfo;
}

const EventTooltipCard: React.FC<EventTooltipCardProps> = ({ event, currency, benchmark }) => {
  const isBuy = event.event_type === 'buy';
  const isMixed = event.event_type === 'mixed';
  const isSell = event.event_type === 'sell';
  const accent = eventAccent(event);
  const delta = event.portfolio_value - event.benchmark_value;
  const portfolioLeading = delta >= 0;

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
        padding: '10px 12px',
        borderRadius: 14,
        backgroundColor: 'var(--bg-elevated)',
        border: '1px solid var(--glass-border)',
        boxShadow: '0 12px 40px rgba(0,0,0,0.45)',
        fontFamily: 'inherit',
        minWidth: 168,
        maxWidth: 210,
        position: 'relative',
        zIndex: 300,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
        <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: accent }}>
          {isMixed ? 'Mixed day' : isBuy ? 'Buy' : 'Sell'}
        </span>
        <span style={{ fontSize: 10, color: 'var(--text-dimmed)', textAlign: 'right', lineHeight: 1.3 }}>
          {new Date(event.timestamp).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}
        </span>
      </div>

      <p style={{ margin: 0, fontSize: 12, fontWeight: 600, color: 'var(--text-primary)', lineHeight: 1.35 }}>
        {event.asset_name}
        {event.trade_count > 1 && (
          <span style={{ color: 'var(--text-dimmed)', fontWeight: 500 }}> · {event.trade_count} trades</span>
        )}
      </p>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4, paddingTop: 4, borderTop: '1px solid var(--glass-border)' }}>
        {isMixed ? (
          <>
            {event.buy_notional > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
                <span style={{ color: 'var(--text-dimmed)' }}>Buy flow</span>
                <span style={{ fontWeight: 700, color: PORTFOLIO_COLOR }}>{fmtValue(event.buy_notional, currency)}</span>
              </div>
            )}
            {event.sell_notional > 0 && (
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
                <span style={{ color: 'var(--text-dimmed)' }}>Sell flow</span>
                <span style={{ fontWeight: 700, color: '#e06c6c' }}>{fmtValue(event.sell_notional, currency)}</span>
              </div>
            )}
          </>
        ) : (
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
            <span style={{ color: 'var(--text-dimmed)' }}>{isSell ? 'Sold' : 'Invested'}</span>
            <span style={{ fontWeight: 700, color: isSell ? '#e06c6c' : PORTFOLIO_COLOR }}>{fmtValue(event.notional, currency)}</span>
          </div>
        )}
        {event.benchmark_buy_amount != null && event.benchmark_buy_amount > 0 && (
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
            <span style={{ color: 'var(--text-dimmed)' }}>{benchmark.symbol} mirror</span>
            <span style={{ fontWeight: 700, color: benchmark.color }}>{fmtValue(event.benchmark_buy_amount, currency)}</span>
          </div>
        )}
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4, paddingTop: 4, borderTop: '1px solid var(--glass-border)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
          <span style={{ color: 'var(--text-dimmed)' }}>Portfolio</span>
          <span style={{ fontWeight: 700, color: PORTFOLIO_COLOR }}>{fmtValue(event.portfolio_value, currency)}</span>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
          <span style={{ color: 'var(--text-dimmed)' }}>{benchmark.symbol}</span>
          <span style={{ fontWeight: 700, color: benchmark.color }}>{fmtValue(event.benchmark_value, currency)}</span>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11 }}>
          <span style={{ color: 'var(--text-dimmed)' }}>Gap</span>
          <span style={{ fontWeight: 700, color: portfolioLeading ? PORTFOLIO_COLOR : benchmark.color }}>
            {portfolioLeading ? '+' : '−'}{fmtValue(Math.abs(delta), currency)}
          </span>
        </div>
      </div>
    </div>
  );
};

interface EventCheckpointProps {
  cx?: number;
  cy?: number;
  event: SimulationEventPoint;
  revealed: boolean;
  isHovered: boolean;
  onEnter: (cx: number, cy: number) => void;
  onLeave: () => void;
}

const EventCheckpoint: React.FC<EventCheckpointProps> = ({
  cx = 0,
  cy = 0,
  event,
  revealed,
  isHovered,
  onEnter,
  onLeave,
}) => {
  const accent = eventAccent(event);

  return (
    <g>
      {revealed && (
        <line x1={cx} y1={cy} x2={cx} y2={cy - 10} stroke={accent} strokeWidth={1} opacity={0.35} />
      )}
      <circle
        cx={cx}
        cy={cy}
        r={14}
        fill="transparent"
        style={{ cursor: 'pointer' }}
        onMouseEnter={() => onEnter(cx, cy)}
        onMouseLeave={onLeave}
      />
      <circle
        cx={cx}
        cy={cy}
        r={revealed ? (isHovered ? 7 : 5.5) : 4}
        fill={revealed ? accent : 'var(--bg-base)'}
        stroke={accent}
        strokeWidth={revealed ? (isHovered ? 2.5 : 2) : 1.5}
        opacity={revealed ? 1 : 0.45}
        style={{ pointerEvents: 'none' }}
      />
    </g>
  );
};

const EventChip: React.FC<EventChipProps> = ({
  cx = 0,
  cy = 0,
  event,
  currency,
  ageMs,
  exitAgeMs,
}) => {
  const peak = CHIP_PEAK_OPACITY;
  const opacity = exitAgeMs != null
    ? Math.max(0, peak * (1 - exitAgeMs / CHIP_EXIT_MS))
    : Math.min(peak, (ageMs / CHIP_ENTER_MS) * peak);

  if (opacity <= 0.02) return null;

  const isBuy = event.event_type === 'buy';
  const isMixed = event.event_type === 'mixed';
  const isSell = event.event_type === 'sell';
  const typeLabel = isMixed ? 'Mixed day' : isBuy ? 'Buy' : 'Sell';
  const accent = eventAccent(event);

  const dateLabel = new Date(event.timestamp).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  });

  const w = 152;
  const h = isMixed ? 72 : 58;
  const offsetY = h + 14;

  return (
    <g opacity={opacity} style={{ pointerEvents: 'none' }}>
      <foreignObject x={cx - w / 2} y={cy - offsetY} width={w} height={h + 6}>
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 4,
            padding: '8px 10px',
            borderRadius: 12,
            backgroundColor: 'color-mix(in srgb, var(--bg-elevated) 58%, transparent)',
            border: `1px solid ${isMixed ? 'color-mix(in srgb, var(--glass-border) 55%, transparent)' : `color-mix(in srgb, ${accent} 24%, transparent)`}`,
            boxShadow: '0 8px 28px rgba(0,0,0,0.22)',
            backdropFilter: 'blur(10px)',
            fontFamily: 'inherit',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
            <span
              style={{
                fontSize: 9,
                fontWeight: 700,
                letterSpacing: '0.08em',
                textTransform: 'uppercase',
                color: accent,
              }}
            >
              {typeLabel}
            </span>
            <span style={{ fontSize: 9, color: 'var(--text-dimmed)', fontWeight: 600 }}>
              {dateLabel}
              {event.trade_count > 1 ? ` · ${event.trade_count} trades` : ''}
            </span>
          </div>

          <p
            style={{
              margin: 0,
              fontSize: 11,
              fontWeight: 600,
              lineHeight: 1.25,
              color: 'var(--text-primary)',
              overflow: 'hidden',
              display: '-webkit-box',
              WebkitLineClamp: 2,
              WebkitBoxOrient: 'vertical',
            }}
          >
            {event.asset_name}
          </p>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {isMixed ? (
              <>
                {event.buy_notional > 0 && (
                  <span style={{ fontSize: 10, fontWeight: 700, color: PORTFOLIO_COLOR }}>
                    Buy {fmtValue(event.buy_notional, currency)}
                  </span>
                )}
                {event.sell_notional > 0 && (
                  <span style={{ fontSize: 10, fontWeight: 700, color: '#e06c6c' }}>
                    Sell {fmtValue(event.sell_notional, currency)}
                  </span>
                )}
              </>
            ) : (
              <span
                style={{
                  fontSize: 11,
                  fontWeight: 700,
                  color: isSell ? '#e06c6c' : PORTFOLIO_COLOR,
                }}
              >
                {fmtValue(event.notional, currency)}
              </span>
            )}
          </div>
        </div>
      </foreignObject>
    </g>
  );
};

interface BenchmarkCursorProps {
  head: DisplayPoint;
  color: string;
  xAxisMap?: Record<string, { scale: (v: number) => number }>;
  yAxisMap?: Record<string, { scale: (v: number) => number }>;
  offset?: { top: number; left: number; height: number; width: number };
}

const BenchmarkCursor: React.FC<BenchmarkCursorProps> = ({
  head,
  color,
  xAxisMap,
  yAxisMap,
  offset,
}) => {
  const xAxis = xAxisMap ? Object.values(xAxisMap)[0] : null;
  const yAxis = yAxisMap ? Object.values(yAxisMap)[0] : null;
  if (!xAxis || !yAxis || !offset || !head.xMs) return null;

  const x = xAxis.scale(head.xMs) + offset.left;
  const yBench = yAxis.scale(head.benchmark_value) + offset.top;
  const yTop = offset.top;
  const yBottom = offset.top + offset.height;

  return (
    <g style={{ pointerEvents: 'none' }}>
      <line
        x1={x}
        y1={yTop}
        x2={x}
        y2={yBottom}
        stroke={color}
        strokeWidth={1.5}
        strokeDasharray="5 4"
        opacity={0.45}
      />
      <rect
        x={x - 2}
        y={yBench - 14}
        width={4}
        height={28}
        rx={2}
        fill={color}
        opacity={0.85}
      />
      <line
        x1={x - 10}
        y1={yBench}
        x2={x + 10}
        y2={yBench}
        stroke={color}
        strokeWidth={2}
        opacity={0.9}
      />
    </g>
  );
};

const SimulationChart: React.FC<SimulationChartProps> = ({
  series,
  events,
  summary,
  benchmark,
  currency,
  method,
}) => {
  const [globalT, setGlobalT] = useState(0);
  const [phase, setPhase] = useState<Phase>('idle');
  const [speed, setSpeed] = useState<(typeof SPEEDS)[number]>(1);
  const [activeChips, setActiveChips] = useState<ActiveChip[]>([]);
  const [chipTick, setChipTick] = useState(0);
  const [tooltipAnchor, setTooltipAnchor] = useState<TooltipAnchor | null>(null);

  const rafRef = useRef<number | null>(null);
  const startRef = useRef<number | null>(null);
  const fromTRef = useRef(0);
  const globalTRef = useRef(0);
  const crossedRef = useRef<Set<number>>(new Set());
  const chartRows = useMemo<ChartRow[]>(() => {
    const eventByTs = new Map(events.map((e, i) => [e.timestamp, i]));
    return series.map(point => ({
      ...point,
      eventIndex: eventByTs.get(point.timestamp) ?? null,
    }));
  }, [series, events]);

  const portfolioEventRows = useMemo(
    () => chartRows
      .map((row, rowIndex) => ({ row, rowIndex }))
      .filter(({ row }) => row.eventIndex != null),
    [chartRows],
  );

  const maxIndex = Math.max(0, chartRows.length - 1);
  const playhead = useMemo(() => computePlayhead(chartRows, globalT), [chartRows, globalT]);
  const { data: displayData, head } = playhead;

  const liveStats = useMemo(
    () => computeLiveStats(head, globalT, maxIndex, phase, portfolioEventRows, events),
    [head, globalT, maxIndex, phase, portfolioEventRows, events],
  );

  const xDomain = useMemo((): [number, number] => {
    if (chartRows.length === 0) return [0, 1];
    const start = toXMs(chartRows[0].timestamp);
    const end = toXMs(chartRows[chartRows.length - 1].timestamp);
    const span = Math.max(end - start, 86_400_000);
    const pad = span * 0.03;
    return [start - pad, end + pad];
  }, [chartRows]);

  const yDomain = useMemo((): [number, number] => {
    if (chartRows.length === 0) return [0, 1];
    const vals = chartRows.flatMap(r => [r.portfolio_value, r.benchmark_value]);
    const min = Math.min(...vals);
    const max = Math.max(...vals);
    const pad = (max - min) * 0.1 || max * 0.1 || 100;
    return [Math.max(0, min - pad), max + pad];
  }, [chartRows]);

  const axisDateFormatter = useMemo(() => {
    const fmt = createAxisDateFormatter(chartRows.map(d => d.timestamp));
    return (ms: number) => fmt(new Date(ms).toISOString());
  }, [chartRows]);

  const totalDurationMs = maxIndex * MS_PER_SEGMENT / speed;

  const revealedEventIndices = useMemo(() => {
    const scaled = globalT * maxIndex;
    const set = new Set<number>();
    portfolioEventRows.forEach(({ row, rowIndex }) => {
      if (row.eventIndex == null) return;
      const reached = rowIndex === 0 ? globalT > 0.015 : scaled >= rowIndex - 0.001;
      if (reached) set.add(row.eventIndex);
    });
    if (phase === 'complete') {
      events.forEach((_, idx) => set.add(idx));
    }
    return set;
  }, [globalT, maxIndex, portfolioEventRows, phase, events]);

  const stopLoop = useCallback(() => {
    if (rafRef.current != null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    startRef.current = null;
  }, []);

  const reset = useCallback((autoPlay = false) => {
    stopLoop();
    crossedRef.current = new Set();
    setActiveChips([]);
    setGlobalT(0);
    fromTRef.current = 0;
    setTooltipAnchor(null);
    setPhase(autoPlay ? 'playing' : 'idle');
  }, [stopLoop]);

  const togglePlay = useCallback(() => {
    if (phase === 'complete') {
      reset(true);
      return;
    }
    if (phase === 'playing') {
      stopLoop();
      fromTRef.current = globalT;
      setPhase('idle');
    } else {
      fromTRef.current = globalT;
      setPhase('playing');
    }
  }, [phase, globalT, reset, stopLoop]);

  const portfolioTimelineKey = useMemo(
    () => events.map(e => (
      `${e.timestamp}|${e.event_type}|${e.buy_notional}|${e.sell_notional}|${e.trade_count}|${e.asset_name}`
    )).join(';'),
    [events],
  );

  useEffect(() => {
    crossedRef.current = new Set();
    setActiveChips([]);
    setGlobalT(0);
    fromTRef.current = 0;
    setTooltipAnchor(null);
    setPhase('idle');
  }, [portfolioTimelineKey]);

  useEffect(() => {
    if (phase !== 'playing') return;
    fromTRef.current = globalTRef.current;
    startRef.current = null;
  }, [speed]);

  useEffect(() => {
    if (phase !== 'playing' || maxIndex <= 0) {
      stopLoop();
      return undefined;
    }

    startRef.current = null;
    let prevScaled = fromTRef.current * maxIndex;

    const tick = (now: number) => {
      if (startRef.current == null) startRef.current = now;
      const elapsed = now - startRef.current;
      const nextT = Math.min(1, fromTRef.current + elapsed / totalDurationMs);
      globalTRef.current = nextT;

      setGlobalT(nextT);

      const scaled = nextT * maxIndex;
      portfolioEventRows.forEach(({ row, rowIndex }) => {
        const eventIdx = row.eventIndex!;
        if (crossedRef.current.has(eventIdx)) return;
        const reached = rowIndex === 0 ? nextT > 0.015 : scaled >= rowIndex && prevScaled < rowIndex;
        if (reached) {
          crossedRef.current.add(eventIdx);
          setActiveChips(prev => pushActiveChip(prev, eventIdx, now));
        }
      });
      prevScaled = scaled;

      if (nextT >= 1) {
        stopLoop();
        setPhase('complete');
        const missedIndices = portfolioEventRows
          .map(({ row }) => row.eventIndex!)
          .filter(eventIdx => !crossedRef.current.has(eventIdx));
        missedIndices.forEach(eventIdx => crossedRef.current.add(eventIdx));
        if (missedIndices.length > 0) {
          setActiveChips(prev => {
            let chips = prev;
            for (const eventIdx of missedIndices.slice(-MAX_CHIP_TRAIL)) {
              chips = pushActiveChip(chips, eventIdx, now);
            }
            return chips;
          });
        }
        return;
      }

      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return stopLoop;
  }, [phase, maxIndex, totalDurationMs, chartRows, portfolioEventRows, stopLoop]);

  useEffect(() => () => stopLoop(), [stopLoop]);

  useEffect(() => {
    if (activeChips.length === 0) return undefined;
    const id = window.setInterval(() => setChipTick(t => t + 1), 120);
    return () => clearInterval(id);
  }, [activeChips.length]);

  const now = performance.now();
  const visibleChips = pruneVisibleChips(activeChips, now);

  const deltaPositive = liveStats.deltaPct >= 0;
  const isPlaying = phase === 'playing';
  const benchmarkShortLabel = benchmark.label.split(' ')[0];

  return (
    <div className="mb-5">
      <div
        className="relative rounded-3xl"
        style={{
          border: '1px solid var(--glass-border)',
          boxShadow: '0 32px 100px rgba(0,0,0,0.35)',
        }}
      >
        <div
          className="absolute inset-0 overflow-hidden rounded-3xl pointer-events-none"
          style={{
            background: 'linear-gradient(165deg, color-mix(in srgb, var(--bg-surface) 95%, #52c07a 5%) 0%, var(--bg-base) 55%, color-mix(in srgb, var(--bg-base) 92%, var(--bg-surface) 8%) 100%)',
          }}
        />
        <div
          className="absolute inset-0 pointer-events-none opacity-40"
          style={{
            background: 'radial-gradient(ellipse 80% 50% at 50% 0%, rgba(82,192,122,0.15), transparent 70%)',
          }}
        />

        <div className="relative z-0 px-5 pt-5 pb-3 sm:px-7 sm:pt-6">
          <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 mb-4">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.2em] mb-1" style={{ color: 'var(--text-dimmed)' }}>
                Simulation replay
              </p>
              <h2 className="text-xl sm:text-2xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
                You vs {benchmark.label}
              </h2>
              <p className="text-xs mt-1 max-w-lg" style={{ color: 'var(--text-dimmed)' }}>
                {method.replaceAll('_', ' ')} — benchmark buys mirror your buys; sells are not mirrored.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5 p-1 rounded-full shrink-0" style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}>
              {SPEEDS.map(s => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSpeed(s)}
                  className="relative px-3 py-1.5 rounded-full text-[10px] font-semibold transition-colors"
                  style={{ color: speed === s ? 'var(--text-primary)' : 'var(--text-dimmed)' }}
                >
                  {speed === s && (
                    <motion.div
                      layoutId="sim-speed-active"
                      className="absolute inset-0 rounded-full"
                      style={{ backgroundColor: 'var(--bg-surface)' }}
                      transition={{ type: 'spring', bounce: 0.2, duration: 0.35 }}
                    />
                  )}
                  <span className="relative z-10">{s}×</span>
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-2">
            {[
              {
                label: 'Portfolio',
                value: liveStats.portfolioValue,
                pct: liveStats.portfolioReturnPct,
                color: PORTFOLIO_COLOR,
              },
              {
                label: benchmarkShortLabel,
                value: liveStats.benchmarkValue,
                pct: liveStats.benchmarkReturnPct,
                color: benchmark.color,
              },
              {
                label: 'Delta',
                value: liveStats.deltaPct,
                isDelta: true,
                color: deltaPositive ? PORTFOLIO_COLOR : '#e06c6c',
              },
              {
                label: 'Events',
                value: liveStats.eventCount,
                isCount: true,
                color: 'var(--text-primary)',
              },
            ].map(stat => (
              <div
                key={stat.label}
                className="rounded-xl px-3 py-2 backdrop-blur-sm"
                style={{ backgroundColor: 'color-mix(in srgb, var(--bg-input) 70%, transparent)' }}
              >
                <p className="text-[10px] uppercase tracking-wide mb-0.5 truncate" style={{ color: 'var(--text-dimmed)' }}>{stat.label}</p>
                {'isDelta' in stat && stat.isDelta ? (
                  <>
                    <FlowPercent {...FLOW_LIVE} value={stat.value} maximumFractionDigits={1} style={{ color: stat.color }} />
                    <p className="text-[10px] mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
                      Portfolio vs {benchmarkShortLabel} return
                    </p>
                  </>
                ) : 'isCount' in stat && stat.isCount ? (
                  <PrivateAmount value={stat.value as number} className="text-sm font-bold tabular" style={{ color: stat.color }} />
                ) : (
                  <div>
                    <FlowCompactCurrency {...FLOW_LIVE} value={stat.value as number} currency={currency} style={{ color: stat.color }} />
                    {'pct' in stat && stat.pct != null && (
                      <p className="text-[10px] tabular mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
                        <FlowPercent {...FLOW_LIVE} value={stat.pct} maximumFractionDigits={1} />
                      </p>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-20 px-2 sm:px-4 pb-16 overflow-visible">
          <div className="relative h-[400px] overflow-visible">
            <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={displayData} margin={{ top: 48, right: 16, left: 0, bottom: 8 }}>
              <defs>
                <linearGradient id="simPortfolioGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={PORTFOLIO_COLOR} stopOpacity={0.3} />
                  <stop offset="100%" stopColor={PORTFOLIO_COLOR} stopOpacity={0} />
                </linearGradient>
                <filter id="simGlow">
                  <feGaussianBlur stdDeviation="2.5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>
              <CartesianGrid strokeDasharray="4 6" stroke="rgba(255,255,255,0.06)" vertical={false} />
              <XAxis
                dataKey="xMs"
                type="number"
                scale="time"
                domain={xDomain}
                tickFormatter={axisDateFormatter}
                tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
                axisLine={false}
                tickLine={false}
                interval="preserveStartEnd"
                allowDataOverflow
              />
              <YAxis
                tickFormatter={v => fmtValue(v, currency)}
                tick={{ fill: 'var(--text-dimmed)', fontSize: 10 }}
                axisLine={false}
                tickLine={false}
                width={58}
                domain={yDomain}
                allowDataOverflow
              />
              <Line
                type="linear"
                dataKey="benchmark_value"
                stroke={benchmark.color}
                strokeWidth={2.5}
                dot={false}
                isAnimationActive={false}
                activeDot={false}
              />
              <Area
                type="linear"
                dataKey="portfolio_value"
                stroke={PORTFOLIO_COLOR}
                strokeWidth={2.5}
                fill="url(#simPortfolioGrad)"
                dot={false}
                isAnimationActive={false}
                activeDot={false}
              />
              <Customized
                component={(props: Record<string, unknown>) => (
                  <BenchmarkCursor
                    {...(props as unknown as BenchmarkCursorProps)}
                    head={head}
                    color={benchmark.color}
                  />
                )}
              />
              {events.map((event, eventIdx) => {
                const row = chartRows.find(r => r.eventIndex === eventIdx);
                if (!row) return null;
                return (
                  <ReferenceDot
                    key={`checkpoint-${eventIdx}`}
                    x={toXMs(row.timestamp)}
                    y={row.portfolio_value}
                    r={0}
                    shape={(props: { cx?: number; cy?: number }) => (
                      <EventCheckpoint
                        cx={props.cx}
                        cy={props.cy}
                        event={event}
                        revealed={revealedEventIndices.has(eventIdx)}
                        isHovered={tooltipAnchor?.eventIndex === eventIdx}
                        onEnter={(cx, cy) => setTooltipAnchor({ eventIndex: eventIdx, x: cx, y: cy })}
                        onLeave={() => setTooltipAnchor(null)}
                      />
                    )}
                  />
                );
              })}
              {visibleChips.map(chip => {
                const event = events[chip.eventIndex];
                const row = chartRows.find(r => r.eventIndex === chip.eventIndex);
                if (!event || !row) return null;
                void chipTick;
                return (
                  <ReferenceDot
                    key={`chip-${chip.eventIndex}-${chip.shownAt}`}
                    x={toXMs(row.timestamp)}
                    y={row.portfolio_value}
                    r={0}
                    shape={(props: { cx?: number; cy?: number }) => (
                      <EventChip
                        cx={props.cx}
                        cy={props.cy}
                        event={event}
                        currency={currency}
                        ageMs={now - chip.shownAt}
                        exitAgeMs={chip.exitAt != null ? now - chip.exitAt : null}
                      />
                    )}
                  />
                );
              })}
              {head.xMs > 0 && (
                <>
                  <ReferenceLine
                    x={head.xMs}
                    stroke="rgba(255,255,255,0.06)"
                    strokeWidth={1}
                  />
                  <ReferenceDot
                    x={head.xMs}
                    y={head.portfolio_value}
                    r={isPlaying ? 6 : 5}
                    fill={PORTFOLIO_COLOR}
                    stroke="var(--bg-base)"
                    strokeWidth={2.5}
                    filter="url(#simGlow)"
                  />
                  <ReferenceDot
                    x={head.xMs}
                    y={head.benchmark_value}
                    r={isPlaying ? 5 : 4}
                    fill={benchmark.color}
                    stroke="var(--bg-base)"
                    strokeWidth={2}
                  />
                </>
              )}
            </ComposedChart>
          </ResponsiveContainer>

          {tooltipAnchor && events[tooltipAnchor.eventIndex] && (
            <div
              className="absolute z-[300] pointer-events-none"
              style={{
                left: tooltipAnchor.x,
                top: tooltipAnchor.y,
                transform: tooltipAnchor.y < 180
                  ? 'translate(-50%, 14px)'
                  : 'translate(-50%, calc(-100% - 14px))',
              }}
            >
              <EventTooltipCard
                event={events[tooltipAnchor.eventIndex]}
                currency={currency}
                benchmark={benchmark}
              />
            </div>
          )}

          <div className="absolute top-3 right-5 sm:right-8 z-10 flex items-center gap-3 text-[10px] uppercase tracking-widest" style={{ color: 'var(--text-dimmed)' }}>
            <span className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: PORTFOLIO_COLOR }} />
              Portfolio
            </span>
            <span className="flex items-center gap-1.5">
              <span
                className="w-2 h-2 rounded-full border-2"
                style={{ borderColor: PORTFOLIO_COLOR, backgroundColor: 'transparent' }}
              />
              Checkpoint
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-4 h-0.5 rounded" style={{ backgroundColor: benchmark.color }} />
              {benchmark.symbol}
            </span>
          </div>
          </div>
        </div>

        <div className="absolute bottom-0 inset-x-0 z-0 h-1" style={{ backgroundColor: 'var(--bg-input)' }}>
          <div
            className="h-full origin-left transition-[width] duration-75 ease-linear"
            style={{
              width: `${globalT * 100}%`,
              backgroundColor: PORTFOLIO_COLOR,
            }}
          />
        </div>
      </div>

      <div className="flex items-center justify-center gap-3 mt-4">
        <button
          type="button"
          onClick={togglePlay}
          className="flex items-center justify-center w-11 h-11 rounded-full transition-opacity hover:opacity-90"
          style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
          aria-label={phase === 'complete' ? 'Replay' : isPlaying ? 'Pause' : 'Play'}
        >
          {phase === 'complete' || !isPlaying ? (
            <Play className="w-4 h-4 ml-0.5" />
          ) : (
            <Pause className="w-4 h-4" />
          )}
        </button>
        <button
          type="button"
          onClick={() => reset()}
          className="flex items-center justify-center w-9 h-9 rounded-full"
          style={{ backgroundColor: 'var(--bg-input)', color: 'var(--text-secondary)' }}
          aria-label="Restart"
        >
          <RotateCcw className="w-4 h-4" />
        </button>
        <span className="text-xs tabular" style={{ color: 'var(--text-dimmed)' }}>
          {Math.round(globalT * 100)}%
        </span>
      </div>

      <AnimatePresence>
        {phase === 'complete' && (
          <motion.p
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="text-center text-xs mt-2"
            style={{ color: 'var(--text-dimmed)' }}
          >
            Simulation complete — portfolio{' '}
            <strong style={{ color: deltaPositive ? PORTFOLIO_COLOR : '#e06c6c' }}>
              {deltaPositive ? 'beat' : 'trailed'} {benchmark.symbol}
            </strong>{' '}
            by <FlowPercent value={Math.abs(liveStats.deltaPct)} maximumFractionDigits={1} />
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
};

export default SimulationChart;
