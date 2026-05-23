import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { BarChart3, Globe2, Layers, TrendingUp, Wallet } from 'lucide-react';

interface AuthLayoutProps {
  children: React.ReactNode;
  mobileTitle?: string;
  mobileSubtitle?: string;
  /** Alternate link shown below the form on mobile footer */
  footer?: React.ReactNode;
}

const FEATURES = [
  { icon: TrendingUp, label: 'Live net worth across stocks, crypto, property, and cash' },
  { icon: BarChart3, label: 'Analytics, allocation history, and risk alignment' },
  { icon: Globe2, label: 'Multi-currency display with snapshot tracking' },
];

const AuthLayout: React.FC<AuthLayoutProps> = ({
  children,
  mobileTitle = 'Welcome back',
  mobileSubtitle = 'Sign in to your dashboard',
  footer,
}) => (
  <div
    className="min-h-screen min-h-[100dvh] flex flex-col lg:grid lg:grid-cols-2"
    style={{ backgroundColor: 'var(--bg-base)' }}
  >
    {/* ── Brand panel (desktop) / compact header (mobile) ── */}
    <div
      className="relative overflow-hidden shrink-0 lg:min-h-screen lg:flex lg:flex-col lg:justify-between"
      style={{
        background: 'linear-gradient(160deg, rgba(16,185,129,0.12) 0%, rgba(99,102,241,0.08) 45%, transparent 100%)',
      }}
    >
      <div
        className="absolute inset-0 pointer-events-none lg:block hidden"
        style={{
          background: 'radial-gradient(ellipse 80% 60% at 20% 20%, rgba(74,222,128,0.14) 0%, transparent 65%)',
        }}
      />

      <div className="relative z-10 px-5 pt-[max(1.25rem,env(safe-area-inset-top))] pb-4 lg:px-12 lg:pt-12 lg:pb-0">
        <Link
          to="/welcome"
          className="inline-flex items-center gap-2.5 px-3 py-1.5 rounded-full transition-opacity hover:opacity-80"
          style={{
            backgroundColor: 'var(--pill-bg)',
            border: '1px solid var(--pill-border)',
          }}
        >
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-emerald-500 to-cyan-400 flex items-center justify-center shrink-0">
            <Wallet className="w-3.5 h-3.5 text-white" />
          </div>
          <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>WealthGraph</span>
        </Link>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.05 }}
        className="relative z-10 hidden lg:flex flex-col gap-8 px-12 py-8 flex-1 max-w-lg"
      >
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-widest mb-4" style={{ color: 'var(--green-primary)' }}>
            Personal wealth OS
          </p>
          <h1 className="text-4xl xl:text-5xl font-bold tracking-tight leading-[1.08] mb-4" style={{ color: 'var(--text-primary)' }}>
            See everything you own in one place.
          </h1>
          <p className="text-base leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
            Track assets, debt, and performance without spreadsheets — built for clarity, not complexity.
          </p>
        </div>

        <ul className="space-y-4">
          {FEATURES.map(({ icon: Icon, label }) => (
            <li key={label} className="flex items-start gap-3">
              <div
                className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0 mt-0.5"
                style={{ backgroundColor: 'rgba(255,255,255,0.05)', border: '1px solid var(--glass-border)' }}
              >
                <Icon className="w-4 h-4" style={{ color: 'var(--green-primary)' }} />
              </div>
              <span className="text-sm leading-relaxed pt-1.5" style={{ color: 'var(--text-secondary)' }}>{label}</span>
            </li>
          ))}
        </ul>
      </motion.div>

      <div className="relative z-10 hidden lg:flex items-center gap-2 px-12 pb-10 text-xs" style={{ color: 'var(--text-dimmed)' }}>
        <Layers className="w-3.5 h-3.5" />
        <span>Plugin-based asset modules · Snapshots · FX-aware analytics</span>
      </div>

      {/* Mobile hero strip */}
      <div className="relative z-10 px-5 pb-2 lg:hidden">
        <h2 className="text-xl font-bold tracking-tight" style={{ color: 'var(--text-primary)' }}>
          {mobileTitle}
        </h2>
        <p className="text-sm mt-1" style={{ color: 'var(--text-dimmed)' }}>
          {mobileSubtitle}
        </p>
      </div>
    </div>

    {/* ── Form panel ── */}
    <div
      className="flex-1 flex flex-col justify-center px-4 py-6 sm:px-8 lg:px-12 lg:py-12"
      style={{ paddingBottom: 'max(1.5rem, env(safe-area-inset-bottom))' }}
    >
      <div className="w-full max-w-md mx-auto flex flex-col gap-6">
        {children}
        {footer && (
          <div className="lg:hidden text-center text-xs" style={{ color: 'var(--text-dimmed)' }}>
            {footer}
          </div>
        )}
      </div>
    </div>
  </div>
);

export default AuthLayout;
