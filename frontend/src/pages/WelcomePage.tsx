import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Wallet, ArrowRight, ArrowUpRight } from 'lucide-react';
import { motion } from 'framer-motion';

const WelcomePage: React.FC = () => {
  const navigate = useNavigate();

  return (
    <div
      className="min-h-screen flex flex-col items-center justify-between px-6 py-12 relative overflow-hidden"
      style={{ backgroundColor: 'var(--bg-base)' }}
    >
      {/* Background radial accent */}
      <div
        className="absolute inset-0 pointer-events-none"
        style={{
          background: 'radial-gradient(ellipse 90% 55% at 50% 0%, rgba(99,102,241,0.1) 0%, transparent 70%)',
        }}
      />

      {/* Top — Logo pill */}
      <motion.div
        initial={{ opacity: 0, y: -16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative z-10 flex items-center gap-2.5 px-4 py-2 rounded-full"
        style={{
          backgroundColor: 'var(--pill-bg)',
          border: '1px solid var(--pill-border)',
        }}
      >
        <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-emerald-500 to-cyan-400 flex items-center justify-center shrink-0">
          <Wallet className="w-3.5 h-3.5 text-white" />
        </div>
        <span className="text-sm font-semibold text-white">WealthGraph</span>
      </motion.div>

      {/* Center — Headline */}
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.1 }}
        className="relative z-10 flex flex-col items-center text-center max-w-xs"
      >
        <h1 className="text-5xl font-bold leading-[1.1] tracking-tight mb-4 text-white">
          Hi, I'm{' '}
          <span
            className="font-black italic"
            style={{ color: 'var(--green-primary)' }}
          >
            WealthGraph.
          </span>
        </h1>

        <p className="text-lg text-neutral-400 leading-relaxed mb-2">
          We can start two ways.
        </p>
        <p
          className="text-[11px] tracking-widest uppercase"
          style={{ color: 'var(--nav-inactive-icon)' }}
        >
          No complexity. Just clarity.
        </p>
      </motion.div>

      {/* Bottom — CTAs */}
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, delay: 0.2 }}
        className="relative z-10 w-full max-w-xs flex flex-col gap-3"
      >
        {/* Primary CTA */}
        <button
          onClick={() => navigate('/register')}
          className="w-full flex items-center justify-between bg-white text-black text-sm font-semibold px-5 py-4 rounded-2xl hover:bg-neutral-100 active:scale-[0.98] transition-all shadow-lg"
        >
          <span>You connect your assets.</span>
          <ArrowRight className="w-4 h-4 shrink-0" />
        </button>

        {/* Secondary CTA */}
        <button
          onClick={() => navigate('/login')}
          className="w-full flex items-center justify-between text-sm font-medium px-5 py-4 rounded-2xl transition-all active:scale-[0.98]"
          style={{
            backgroundColor: 'var(--pill-bg)',
            border: '1px solid var(--pill-border)',
            color: 'var(--text-primary)',
          }}
        >
          <span>Or I sign in</span>
          <ArrowUpRight className="w-4 h-4 shrink-0 text-neutral-500" />
        </button>

        {/* Tag */}
        <p
          className="text-center text-[10px] tracking-widest uppercase mt-2"
          style={{ color: 'var(--nav-inactive-icon)' }}
        >
          A clearer way to think about money
        </p>
      </motion.div>
    </div>
  );
};

export default WelcomePage;
