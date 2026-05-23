import React from 'react';
import { motion } from 'framer-motion';
import useAuthStore from '@store/useAuthStore';
import TodayInsightsSection from '@features/today/components/TodayInsightsSection';
import PortfolioChatPanel from '@features/chat/components/PortfolioChatPanel';
import PrivacyModeToggle from '@components/shared/PrivacyModeToggle';

const TodayPage: React.FC = () => {
  const user = useAuthStore((s: any) => s.user);

  const now = new Date();
  const timeStr = now.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
  const hour = now.getHours();
  const salutation =
    hour < 5  ? 'Good night'      :
    hour < 12 ? 'Good morning'    :
    hour < 17 ? 'Good afternoon'  :
    'Good evening';

  const name = user?.username
    ? user.username.charAt(0).toUpperCase() + user.username.slice(1)
    : 'there';

  return (
    <div className="max-w-md lg:max-w-6xl mx-auto w-full flex flex-col min-h-[calc(100vh-160px)] pb-28 lg:pb-8 lg:px-2">

      <div className="flex items-center justify-between gap-3 mb-3">
        <motion.p
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4 }}
          className="text-[11px] tracking-widest uppercase tabular"
          style={{ color: 'var(--nav-inactive-icon)' }}
        >
          Today · {timeStr}
        </motion.p>
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4 }}
        >
          <PrivacyModeToggle variant="pill" />
        </motion.div>
      </div>

      <motion.h1
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.05 }}
        className="text-4xl lg:text-5xl font-bold leading-tight mb-6 lg:mb-8 text-white"
      >
        {salutation},<br />
        <em style={{ color: 'var(--green-primary)' }}>{name}.</em>
      </motion.h1>

      <motion.div
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, delay: 0.12 }}
        className="mb-5 lg:mb-6 flex-1 min-h-0"
      >
        <TodayInsightsSection />
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, delay: 0.22 }}
      >
        <PortfolioChatPanel />
      </motion.div>
    </div>
  );
};

export default TodayPage;
