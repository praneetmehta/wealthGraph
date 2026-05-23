import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Home,
  BarChart2,
  LineChart,
  Newspaper,
  Wallet,
  Sun,
  Moon,
  User,
} from 'lucide-react';
import useThemeStore from '@store/useThemeStore';
import PrivacyModeToggle from '@components/shared/PrivacyModeToggle';

const navItems = [
  { icon: Home,      label: 'Today',     path: '/',          disabled: false },
  { icon: BarChart2, label: 'Wealth',    path: '/wealth',    disabled: false },
  { icon: LineChart, label: 'Analytics', path: '/analytics', disabled: false },
  { icon: Newspaper, label: 'Newsroom',  path: '/news',      disabled: false },
  { icon: User,      label: 'Profile',   path: '/profile',   disabled: false },
];

const DesktopSidebar: React.FC = () => {
  const location = useLocation();
  const { theme, toggleTheme } = useThemeStore();
  const isActive = (path: string) => location.pathname === path;

  return (
    <nav className="fixed left-5 top-1/2 -translate-y-1/2 z-50">
      <motion.div
        initial={{ x: -80, opacity: 0 }}
        animate={{ x: 0, opacity: 1 }}
        transition={{ type: 'spring', bounce: 0.25, duration: 0.6 }}
        className="flex flex-col items-center gap-1 px-3 py-4 rounded-[28px] shadow-2xl"
        style={{
          backgroundColor: 'var(--pill-bg)',
        }}
      >
        {/* Logo */}
        <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-500 to-cyan-500 flex items-center justify-center mb-2 shadow-glow-emerald shrink-0">
          <Wallet className="w-4 h-4 text-white" />
        </div>

        {/* Divider */}
        <div className="w-5 h-px bg-white/15 mb-1" />

        {/* Nav icons */}
        {navItems.map((item) => {
          const active = isActive(item.path);
          const button = (
            <div
              key={item.path}
              className={`relative flex items-center justify-center w-10 h-10 rounded-full transition-colors duration-200 group ${
                item.disabled ? 'opacity-30 cursor-not-allowed' : ''
              }`}
              title={item.label}
            >
              {active && (
                <motion.div
                  layoutId="sidebar-nav-active"
                  className="absolute inset-0 rounded-full"
                  style={{ backgroundColor: 'var(--nav-active-bg)' }}
                  transition={{ type: 'spring', bounce: 0.2, duration: 0.5 }}
                />
              )}
              <item.icon
                className="relative z-10 w-5 h-5 transition-colors duration-200"
                style={{ color: active ? 'var(--nav-active-icon)' : 'var(--nav-inactive-icon)' }}
              />
            </div>
          );

          return item.disabled ? (
            <div key={item.path}>{button}</div>
          ) : (
            <Link key={item.path} to={item.path}>
              {button}
            </Link>
          );
        })}

        {/* Divider */}
        <div className="w-5 h-px bg-white/15 mt-1 mb-1" />

        {/* Theme toggle */}
        <PrivacyModeToggle size="md" className="!p-0 w-10 h-10 flex items-center justify-center" />
        <button
          onClick={toggleTheme}
          className="flex items-center justify-center w-10 h-10 rounded-full transition-colors"
          style={{ color: 'var(--nav-inactive-icon)' }}
          aria-label={theme === 'light' ? 'Switch to dark mode' : 'Switch to light mode'}
          title={theme === 'light' ? 'Dark mode' : 'Light mode'}
        >
          {theme === 'light' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
        </button>
      </motion.div>
    </nav>
  );
};

export default DesktopSidebar;
