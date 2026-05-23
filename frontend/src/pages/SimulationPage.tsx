import React, { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowLeft, RefreshCw } from 'lucide-react';
import SimulationChart from '@features/simulation/components/SimulationChart';
import { useSimulation } from '@features/simulation/hooks/useSimulation';
import {
  SIMULATION_BENCHMARKS,
  type BenchmarkId,
} from '@features/simulation/services/simulationService';

const SimulationPage: React.FC = () => {
  const [benchmark, setBenchmark] = useState<BenchmarkId>('sp500');
  const {
    data,
    isInitialLoading,
    isFetchingBenchmark,
    displayCurrency,
    isError,
    refetch,
  } = useSimulation(benchmark);

  const hasLoadedOnce = useRef(false);
  if (data) hasLoadedOnce.current = true;

  const showChart = !!data && data.series.length >= 2;
  const showEmpty = !!data && data.series.length < 2;
  const showInitialShimmer = isInitialLoading && !hasLoadedOnce.current;
  const showBenchmarkWait = isFetchingBenchmark && !showChart && hasLoadedOnce.current;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.45 }}
      className="max-w-5xl mx-auto min-h-[calc(100dvh-8rem)] flex flex-col"
    >
      <div className="flex items-center justify-between gap-3 mb-5 shrink-0">
        <Link
          to="/analytics"
          className="flex items-center gap-2 text-xs font-medium transition-opacity hover:opacity-80"
          style={{ color: 'var(--text-dimmed)' }}
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          Analytics
        </Link>
        <div className="flex items-center gap-2">
          <div className="flex gap-1 p-1 rounded-full" style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}>
            {SIMULATION_BENCHMARKS.map(b => (
              <button
                key={b.id}
                type="button"
                onClick={() => setBenchmark(b.id)}
                className="relative px-3 py-1.5 rounded-full text-[10px] font-semibold tracking-wide transition-colors whitespace-nowrap"
                style={{ color: benchmark === b.id ? 'var(--text-primary)' : 'var(--nav-inactive-icon)' }}
              >
                {benchmark === b.id && (
                  <motion.div
                    layoutId="sim-benchmark-active"
                    className="absolute inset-0 rounded-full"
                    style={{ backgroundColor: 'var(--bg-surface)', boxShadow: '0 1px 4px rgba(0,0,0,0.35)' }}
                    transition={{ type: 'spring', bounce: 0.2, duration: 0.4 }}
                  />
                )}
                <span className="relative z-10 flex items-center gap-1.5">
                  {isFetchingBenchmark && benchmark === b.id && (
                    <span className="w-1.5 h-1.5 rounded-full animate-pulse" style={{ backgroundColor: b.color }} />
                  )}
                  {b.label}
                </span>
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => refetch()}
            disabled={isInitialLoading}
            className="flex items-center justify-center w-8 h-8 rounded-full transition-opacity disabled:opacity-40"
            style={{ backgroundColor: 'var(--bg-input)', color: 'var(--text-secondary)' }}
            aria-label="Refresh simulation"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isInitialLoading || isFetchingBenchmark ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="text-center mb-6 shrink-0">
        <motion.h1
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1, duration: 0.5 }}
          className="text-3xl sm:text-4xl font-bold tracking-tight"
          style={{ color: 'var(--text-primary)' }}
        >
          Simulation Mode
        </motion.h1>
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.2, duration: 0.5 }}
          className="text-sm mt-1.5"
          style={{ color: 'var(--text-dimmed)' }}
        >
          Step through every trade — see how you stack up against the benchmark
        </motion.p>
      </div>

      <div className="flex-1 flex flex-col justify-center">
        {showInitialShimmer && (
          <div className="rounded-3xl overflow-hidden" style={{ border: '1px solid var(--glass-border)' }}>
            <div className="h-[520px] shimmer" />
          </div>
        )}

        {isError && !data && !showInitialShimmer && (
          <div className="finance-card p-10 text-center">
            <p className="text-sm font-medium mb-1" style={{ color: 'var(--text-primary)' }}>Could not load simulation</p>
            <p className="text-xs mb-4" style={{ color: 'var(--text-dimmed)' }}>Check your connection and try again.</p>
            <button
              type="button"
              onClick={() => refetch()}
              className="text-sm font-semibold px-4 py-2 rounded-full"
              style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
            >
              Retry
            </button>
          </div>
        )}

        {showBenchmarkWait && (
          <div
            className="finance-card flex flex-col items-center justify-center gap-3 h-[520px]"
            style={{ border: '1px solid var(--glass-border)' }}
          >
            <RefreshCw className="w-5 h-5 animate-spin" style={{ color: 'var(--text-dimmed)' }} />
            <p className="text-xs" style={{ color: 'var(--text-dimmed)' }}>
              Loading {SIMULATION_BENCHMARKS.find(b => b.id === benchmark)?.label ?? 'benchmark'}…
            </p>
          </div>
        )}

        {showChart && data && (
          <SimulationChart
            key={`${benchmark}-${data.currency}-${data.events.length}-${data.summary.event_count}`}
            series={data.series}
            events={data.events}
            summary={data.summary}
            benchmark={data.benchmark}
            currency={data.currency || displayCurrency}
            method={data.method}
          />
        )}

        {showEmpty && (
          <div className="finance-card p-10 text-center">
            <p className="text-sm font-medium mb-2" style={{ color: 'var(--text-primary)' }}>No market trades to replay</p>
            <p className="text-xs leading-relaxed max-w-md mx-auto mb-5" style={{ color: 'var(--text-dimmed)' }}>
              Add stock or crypto transactions in Wealth, then return here to replay them against a passive benchmark.
            </p>
            <Link
              to="/wealth"
              className="inline-flex text-sm font-semibold px-4 py-2 rounded-full"
              style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
            >
              Go to Wealth
            </Link>
          </div>
        )}
      </div>
    </motion.div>
  );
};

export default SimulationPage;
