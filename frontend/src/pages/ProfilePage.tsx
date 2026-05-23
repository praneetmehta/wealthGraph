import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { toast } from 'react-hot-toast';
import {
  LogOut, Loader2, User, Sparkles, Sun, Moon, RefreshCw, History, Trash2, AlertTriangle, Eye, EyeOff,
} from 'lucide-react';
import useAuthStore from '@store/useAuthStore';
import useThemeStore from '@store/useThemeStore';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import useOnboardingStore from '@store/useOnboardingStore';
import profileService, { ERASE_ALL_DATA_CONFIRMATION } from '@features/profile/services/profileService';

const RISK_LABELS: Record<number, string> = {
  1: 'Conservative',
  2: 'Cautious',
  3: 'Balanced',
  4: 'Growth',
  5: 'Aggressive',
};

const GOAL_LABELS: Record<string, string> = {
  grow_wealth: 'Grow wealth',
  generate_income: 'Generate income',
  preserve_capital: 'Preserve capital',
  reach_goal: 'Reach a goal',
};

const ProfilePage: React.FC = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const { theme, toggleTheme } = useThemeStore();
  const { displayCurrency, displayCurrencies, setDisplayCurrency } = useDisplayCurrencyStore();
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);
  const togglePrivacyMode = usePrivacyModeStore((s) => s.togglePrivacyMode);
  const { setComplete, setChecked } = useOnboardingStore();
  const [showEraseConfirm, setShowEraseConfirm] = useState(false);
  const [eraseConfirmation, setEraseConfirmation] = useState('');

  const { data: profile, isLoading } = useQuery({
    queryKey: ['profile', 'me'],
    queryFn: profileService.getProfile,
  });

  const eraseDataMutation = useMutation({
    mutationFn: () => profileService.eraseAllData(eraseConfirmation.trim()),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ['profile'] });
      void queryClient.invalidateQueries({ queryKey: ['assets'] });
      void queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      void queryClient.invalidateQueries({ queryKey: ['analytics'] });
      void queryClient.invalidateQueries({ queryKey: ['snapshots'] });
      void queryClient.invalidateQueries({ queryKey: ['snapshot-history'] });
      void queryClient.invalidateQueries({ queryKey: ['transactions'] });
      void queryClient.invalidateQueries({ queryKey: ['corporate-actions'] });
      setComplete(false);
      setChecked(true);
      setShowEraseConfirm(false);
      setEraseConfirmation('');
      toast.success(result.message);
      navigate('/wealth', { replace: true });
    },
    onError: (error: Error) => {
      toast.error(error.message || 'Failed to delete data');
    },
  });

  const prefs = profile?.preference_vector ?? {};
  const riskLabel = RISK_LABELS[Number(prefs.risk_appetite)] ?? null;
  const goalLabel = GOAL_LABELS[String(prefs.investment_goal ?? '')] ?? null;

  const handleSignOut = () => {
    logout();
    setChecked(false);
    setComplete(false);
    navigate('/welcome', { replace: true });
  };

  const handleRetakeOnboarding = () => {
    setComplete(false);
    setChecked(true);
    navigate('/');
  };

  const displayName = user?.username
    ? user.username.charAt(0).toUpperCase() + user.username.slice(1)
    : 'User';

  const canConfirmErase = eraseConfirmation.trim() === ERASE_ALL_DATA_CONFIRMATION;

  const handleCancelErase = () => {
    setShowEraseConfirm(false);
    setEraseConfirmation('');
  };

  return (
    <div className="max-w-lg lg:max-w-2xl mx-auto w-full pb-28 lg:pb-8">
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
      >
        <p className="text-[11px] tracking-widest uppercase mb-2" style={{ color: 'var(--text-dimmed)' }}>
          Account
        </p>
        <h1 className="text-3xl lg:text-4xl font-bold mb-6" style={{ color: 'var(--text-primary)' }}>
          Profile
        </h1>
      </motion.div>

      {/* Identity */}
      <section className="finance-card p-5 mb-4">
        <div className="flex items-center gap-4">
          <div
            className="w-14 h-14 rounded-2xl flex items-center justify-center shrink-0"
            style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}
          >
            <User className="w-6 h-6" style={{ color: 'var(--text-secondary)' }} />
          </div>
          <div className="min-w-0">
            <p className="text-lg font-semibold truncate" style={{ color: 'var(--text-primary)' }}>
              {displayName}
            </p>
            <p className="text-sm truncate" style={{ color: 'var(--text-dimmed)' }}>
              @{user?.username ?? 'unknown'}
            </p>
          </div>
        </div>
      </section>

      {/* Display currency */}
      <section className="finance-card p-5 mb-4">
        <h2 className="text-sm font-semibold mb-1" style={{ color: 'var(--text-primary)' }}>
          Display currency
        </h2>
        <p className="text-xs mb-4" style={{ color: 'var(--text-dimmed)' }}>
          Values across wealth, analytics, and news use this currency.
        </p>
        <div
          className="inline-flex items-center p-1 rounded-full"
          style={{ backgroundColor: 'var(--segment-ctrl-bg)' }}
        >
          {displayCurrencies.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => void setDisplayCurrency(c)}
              className="relative px-3 py-1.5 rounded-full text-xs font-semibold tracking-wide transition-colors"
              style={{ color: displayCurrency === c ? 'var(--text-primary)' : 'var(--nav-inactive-icon)' }}
            >
              {displayCurrency === c && (
                <motion.div
                  layoutId="profile-currency-active"
                  className="absolute inset-0 rounded-full"
                  style={{ backgroundColor: 'var(--bg-surface)', boxShadow: '0 1px 3px rgba(0,0,0,0.35)' }}
                  transition={{ type: 'spring', bounce: 0.2, duration: 0.4 }}
                />
              )}
              <span className="relative z-10">{c}</span>
            </button>
          ))}
        </div>
      </section>

      {/* Financial profile */}
      <section className="finance-card p-5 mb-4">
        <div className="flex items-center justify-between mb-4 gap-3">
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              Financial profile
            </h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
              Used to tailor risk scores and insights.
            </p>
          </div>
          <button
            type="button"
            onClick={handleRetakeOnboarding}
            className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full shrink-0 transition-opacity hover:opacity-80"
            style={{
              backgroundColor: 'var(--bg-input)',
              border: '1px solid var(--glass-border)',
              color: 'var(--text-secondary)',
            }}
          >
            <RefreshCw className="w-3 h-3" />
            Update
          </button>
        </div>

        {isLoading ? (
          <div className="flex items-center gap-2 py-2" style={{ color: 'var(--text-dimmed)' }}>
            <Loader2 className="w-4 h-4 animate-spin" />
            <span className="text-xs">Loading profile…</span>
          </div>
        ) : profile?.onboarding_complete && (riskLabel || goalLabel) ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {riskLabel && (
              <ProfileStat label="Risk appetite" value={riskLabel} icon={<Sparkles className="w-3.5 h-3.5" />} />
            )}
            {goalLabel && (
              <ProfileStat label="Primary goal" value={goalLabel} />
            )}
          </div>
        ) : (
          <p className="text-xs py-1" style={{ color: 'var(--text-dimmed)' }}>
            Complete onboarding to unlock personalized analytics.
          </p>
        )}
      </section>

      {/* Snapshots */}
      <section className="finance-card p-5 mb-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              Snapshots
            </h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-dimmed)' }}>
              Browse history, create snapshots, or backfill month/year-end records.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate('/snapshots')}
            className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full shrink-0 transition-opacity hover:opacity-80"
            style={{
              backgroundColor: 'var(--bg-input)',
              border: '1px solid var(--glass-border)',
              color: 'var(--text-secondary)',
            }}
          >
            <History className="w-3 h-3" />
            Manage
          </button>
        </div>
      </section>

      {/* Privacy */}
      <section className="finance-card p-5 mb-4">
        <h2 className="text-sm font-semibold mb-1" style={{ color: 'var(--text-primary)' }}>
          Privacy mode
        </h2>
        <p className="text-xs mb-4" style={{ color: 'var(--text-dimmed)' }}>
          Hide dollar amounts and counts with ***. Percentages stay visible.
        </p>
        <button
          type="button"
          onClick={togglePrivacyMode}
          className="w-full flex items-center justify-between px-4 py-3 rounded-xl transition-colors hover:bg-white/[0.03]"
          style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}
        >
          <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            Hide amounts
          </span>
          <span className="inline-flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
            {privacyMode ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            {privacyMode ? 'On' : 'Off'}
          </span>
        </button>
      </section>

      {/* Appearance */}
      <section className="finance-card p-5 mb-4">
        <h2 className="text-sm font-semibold mb-4" style={{ color: 'var(--text-primary)' }}>
          Appearance
        </h2>
        <button
          type="button"
          onClick={toggleTheme}
          className="w-full flex items-center justify-between px-4 py-3 rounded-xl transition-colors hover:bg-white/[0.03]"
          style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}
        >
          <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            Theme
          </span>
          <span className="inline-flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
            {theme === 'light' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            {theme === 'light' ? 'Light' : 'Dark'}
          </span>
        </button>
      </section>

      {/* Danger zone */}
      <section
        className="finance-card p-5 mb-4"
        style={{ border: '1px solid rgba(248,113,113,0.18)' }}
      >
        <div className="flex items-start gap-3 mb-4">
          <div
            className="w-9 h-9 rounded-xl flex items-center justify-center shrink-0"
            style={{ backgroundColor: 'rgba(248,113,113,0.1)' }}
          >
            <AlertTriangle className="w-4 h-4" style={{ color: '#f87171' }} />
          </div>
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              Delete all data
            </h2>
            <p className="text-xs mt-0.5 leading-relaxed" style={{ color: 'var(--text-dimmed)' }}>
              Permanently remove assets, transactions, snapshots, and imports. Your login account
              is kept.
            </p>
          </div>
        </div>

        {!showEraseConfirm ? (
          <button
            type="button"
            onClick={() => setShowEraseConfirm(true)}
            className="w-full flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-sm font-semibold transition-colors hover:opacity-90"
            style={{
              backgroundColor: 'rgba(248,113,113,0.08)',
              color: '#f87171',
              border: '1px solid rgba(248,113,113,0.22)',
            }}
          >
            <Trash2 className="w-4 h-4" />
            Delete all portfolio data
          </button>
        ) : (
          <div
            className="rounded-xl p-4 space-y-3"
            style={{ backgroundColor: 'var(--bg-input)', border: '1px solid rgba(248,113,113,0.22)' }}
          >
            <p className="text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
              Type{' '}
              <span className="font-mono font-semibold" style={{ color: '#f87171' }}>
                {ERASE_ALL_DATA_CONFIRMATION}
              </span>{' '}
              to confirm. This cannot be undone.
            </p>
            <input
              type="text"
              value={eraseConfirmation}
              onChange={(e) => setEraseConfirmation(e.target.value)}
              placeholder={ERASE_ALL_DATA_CONFIRMATION}
              autoComplete="off"
              spellCheck={false}
              className="w-full px-3 py-2.5 rounded-lg text-sm font-mono outline-none"
              style={{
                backgroundColor: 'var(--bg-surface)',
                border: '1px solid var(--glass-border)',
                color: 'var(--text-primary)',
              }}
            />
            <div className="flex gap-2">
              <button
                type="button"
                onClick={handleCancelErase}
                disabled={eraseDataMutation.isPending}
                className="flex-1 px-4 py-2.5 rounded-xl text-sm font-semibold transition-opacity hover:opacity-80 disabled:opacity-50"
                style={{
                  backgroundColor: 'var(--bg-surface)',
                  border: '1px solid var(--glass-border)',
                  color: 'var(--text-secondary)',
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => eraseDataMutation.mutate()}
                disabled={!canConfirmErase || eraseDataMutation.isPending}
                className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold transition-opacity hover:opacity-90 disabled:opacity-50"
                style={{
                  backgroundColor: 'rgba(248,113,113,0.15)',
                  color: '#f87171',
                  border: '1px solid rgba(248,113,113,0.35)',
                }}
              >
                {eraseDataMutation.isPending ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Deleting…
                  </>
                ) : (
                  <>
                    <Trash2 className="w-4 h-4" />
                    Confirm delete
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Sign out */}
      <button
        type="button"
        onClick={handleSignOut}
        className="w-full flex items-center justify-center gap-2 px-4 py-3.5 rounded-xl text-sm font-semibold transition-colors"
        style={{
          backgroundColor: 'rgba(248,113,113,0.08)',
          color: '#f87171',
          border: '1px solid rgba(248,113,113,0.22)',
        }}
      >
        <LogOut className="w-4 h-4" />
        Sign out
      </button>
    </div>
  );
};

const ProfileStat: React.FC<{ label: string; value: string; icon?: React.ReactNode }> = ({
  label, value, icon,
}) => (
  <div
    className="rounded-xl px-4 py-3"
    style={{ backgroundColor: 'var(--bg-input)', border: '1px solid var(--glass-border)' }}
  >
    <p className="text-[10px] uppercase tracking-widest mb-1 flex items-center gap-1" style={{ color: 'var(--text-dimmed)' }}>
      {icon}
      {label}
    </p>
    <p className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>{value}</p>
  </div>
);

export default ProfilePage;
