import React, { useEffect } from 'react';
import type { ReactNode } from 'react';
import { Outlet } from 'react-router-dom';
import useAuthStore from '@store/useAuthStore';
import useThemeStore from '@store/useThemeStore';
import useOnboardingStore from '@store/useOnboardingStore';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import usePrivacyModeStore from '@store/usePrivacyModeStore';
import BottomNav from '@components/layout/BottomNav';
import DesktopSidebar from '@components/layout/DesktopSidebar';
import OnboardingFlow from '@features/onboarding/components/OnboardingFlow';
import onboardingService from '@features/onboarding/services/onboardingService';
import PriceStreamListener from '@features/assets/components/PriceStreamListener';
import SnapshotRebuildBanner from '@components/layout/SnapshotRebuildBanner';
import PrivacyModeToggle from '@components/shared/PrivacyModeToggle';
import { Bell, User, Sun, Moon } from 'lucide-react';
import { Link } from 'react-router-dom';

interface LayoutProps {
  children?: ReactNode;
}

const AppLayout: React.FC<LayoutProps> = ({ children }) => {
  const user = useAuthStore((state: any) => state.user);
  const { theme, toggleTheme } = useThemeStore();
  const { checked, complete, setChecked, setComplete } = useOnboardingStore();
  const privacyMode = usePrivacyModeStore((s) => s.privacyMode);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('light', theme === 'light');
  }, [theme]);

  /* Fetch onboarding status once per session after the user is known */
  useEffect(() => {
    if (!user || checked) return;
    onboardingService.getProfile()
      .then(profile => {
        setComplete(profile.onboarding_complete);
        useDisplayCurrencyStore.getState().setFromProfile(
          profile.display_currency || 'EUR',
          profile.display_currencies?.length ? profile.display_currencies : ['EUR', 'INR', 'USD'],
        );
        setChecked(true);
      })
      .catch(() => {
        /* On error, skip onboarding silently rather than block the user */
        setComplete(true);
        setChecked(true);
      });
  }, [user, checked, setComplete, setChecked]);

  return (
    <div
      className="min-h-screen overflow-x-clip"
      style={{ backgroundColor: 'var(--bg-base)', color: 'var(--text-primary)' }}
    >
      <PriceStreamListener />
      <SnapshotRebuildBanner />
      {/* Onboarding overlay — shown once until the user completes or skips */}
      {checked && !complete && (
        <OnboardingFlow onComplete={() => setComplete(true)} />
      )}

      {/* Desktop sidebar — visible on lg+ only */}
      <div className="hidden lg:block">
        <DesktopSidebar />
      </div>

      {/* Mobile top header — visible on < lg only */}
      <header className="lg:hidden bg-transparent pt-8 px-5 pb-2 flex justify-between items-center z-30 relative">
        <Link to="/profile" className="flex items-center gap-3 min-w-0">
          <div className="h-9 w-9 rounded-full bg-neutral-800 flex items-center justify-center overflow-hidden border border-white/10 shrink-0">
            <User className="text-white w-5 h-5" />
          </div>
          <div className="flex flex-col min-w-0">
            <span className="text-[11px] text-neutral-500 uppercase tracking-widest">Account</span>
            <span className="text-sm font-semibold text-white leading-tight truncate">
              {user ? user.username : 'Guest'}
            </span>
          </div>
        </Link>
        <div className="flex items-center gap-2">
          <PrivacyModeToggle variant="pill" />
          <button
            onClick={toggleTheme}
            className="p-2 rounded-full border transition-all"
            style={{
              backgroundColor: 'var(--pill-bg)',
              borderColor: 'var(--pill-border)',
              color: 'var(--nav-inactive-icon)',
            }}
            aria-label={theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'}
          >
            {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
          </button>
          <button
            className="p-2 rounded-full border transition-all"
            style={{
              backgroundColor: 'var(--pill-bg)',
              borderColor: 'var(--pill-border)',
              color: 'var(--nav-inactive-icon)',
            }}
          >
            <Bell className="w-4 h-4" />
          </button>
        </div>
      </header>

      {/* Main content — offset by sidebar on lg+ */}
      <main className="lg:ml-24 min-h-screen">
        <div className="px-4 md:px-8 lg:px-12 py-6 lg:py-8 pb-28 lg:pb-8 max-w-7xl mx-auto">
          {children || <Outlet key={privacyMode ? 'privacy-on' : 'privacy-off'} />}
        </div>
      </main>

      {/* Mobile floating bottom nav — portaled to body for reliable fixed positioning */}
      <BottomNav />
    </div>
  );
};

export default AppLayout;
