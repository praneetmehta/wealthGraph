import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { useLocation, Link } from 'react-router-dom';
import { Home, BarChart2, LineChart, Newspaper, User } from 'lucide-react';
import { motion } from 'framer-motion';

const BottomNav: React.FC = () => {
  const location = useLocation();
  const [mounted, setMounted] = useState(false);
  const isActive = (path: string) => location.pathname === path;

  useEffect(() => {
    setMounted(true);
  }, []);

  const navItems = [
    { icon: Home, path: '/', label: 'Today' },
    { icon: BarChart2, path: '/wealth', label: 'Wealth' },
    { icon: LineChart, path: '/analytics', label: 'Analytics' },
    { icon: Newspaper, path: '/news', label: 'Newsroom' },
    { icon: User, path: '/profile', label: 'Profile' },
  ];

  if (!mounted) {
    return null;
  }

  return createPortal(
    <nav
      aria-label="Main navigation"
      className="fixed inset-x-0 z-[100] flex justify-center pointer-events-none px-4 lg:hidden"
      style={{
        bottom: 'max(1.5rem, env(safe-area-inset-bottom))',
      }}
    >
      <motion.div
        initial={{ y: 24, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ type: 'spring', bounce: 0.25, duration: 0.6 }}
        className="pointer-events-auto flex items-center gap-0.5 px-2 py-2.5 rounded-full shadow-2xl"
        style={{
          backgroundColor: 'var(--pill-bg)',
        }}
      >
        {navItems.map((item) => {
          const active = isActive(item.path);
          return (
            <Link
              key={item.path}
              to={item.path}
              className="relative flex items-center justify-center w-10 h-10 rounded-full transition-colors duration-200 group"
              aria-label={item.label}
            >
              {active && (
                <motion.div
                  layoutId="bottom-nav-active"
                  className="absolute inset-0 rounded-full"
                  style={{ backgroundColor: 'var(--nav-active-bg)' }}
                  transition={{ type: 'spring', bounce: 0.2, duration: 0.5 }}
                />
              )}
              <item.icon
                className="relative z-10 w-5 h-5 transition-colors duration-200"
                style={{ color: active ? 'var(--nav-active-icon)' : 'var(--nav-inactive-icon)' }}
              />
            </Link>
          );
        })}
      </motion.div>
    </nav>,
    document.body,
  );
};

export default BottomNav;
