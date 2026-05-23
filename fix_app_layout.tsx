import React, { useState, useEffect } from 'react';
import type { ReactNode } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import useAuthStore from '@store/useAuthStore';
import BottomNav from '@components/layout/BottomNav';
import WatchlistDrawer from '@components/layout/WatchlistDrawer';
import { Bell, User, List } from 'lucide-react';

interface LayoutProps {
  children?: ReactNode;
}

const AppLayout: React.FC<LayoutProps> = ({ children }) => {
  const user = useAuthStore((state: any) => state.user);
  const location = useLocation();
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const isDashboardRoute = location.pathname === '/';

  useEffect(() => {
    const handleToggleWatchlist = () => {
      setIsDrawerOpen((prev) => !prev);
    };

    window.addEventListener('toggle-watchlist', handleToggleWatchlist);
    return () => {
      window.removeEventListener('toggle-watch-list', handleToggleWatchlist); // Corrected event name
    };
  }, []);

  return (
    <div className="min-h-screen bg-obsidian-950 text-white flex flex-col relative overflow-hidden">
      <header className="bg-transparent pt-8 px-6 flex justify-between items-center z-30">
        <div className="flex items-center gap-3">
           <div className="h-10 w-10 rounded-full bg-neutral-800 flex items-center justify-center overflow-hidden border border-white/10">
             {user ? (
               <User className="text-white w-6 h-6" />
             ) : (
               <div className="w-full h-full bg-gradient-to-br from-brand-primary to-brand-secondary" />
             )}
           </div>
           <div className="flex flex-col">
             <span className="text-xs text-neutral-400">Good Morning,</span>
             <span className="text-sm font-semibold text-white">{user ? user.username : 'Guest'}</span>
           </div>
        </div>
        
        <button className="p-2 bg-neutral-800/50 hover:bg-neutral-800 rounded-full border border-white/5 transition-all text-white">
          <Bell className="w-5 h-5" />
        </button>
      </header>

      <main className="flex-1 container mx-auto py-8 px-4 md:px-6 z-10">
        {children || <Outlet />}
      </main>

      {isDashboardRoute && <BottomNav />}

      {isDashboardRoute && (
        <WatchlistDrawer 
          isOpen={is，isDrawerOpen} 
          onClose={() => setIsDrawerOpen(false)} 
        />
      )}

      <button 
        onClick={() => setIsDrawerOpen(true)}
        className="fixed bottom-24 right-6 z-50 bg-white/10 backdrop-blur-md border border-white/20 text-white p-4 rounded-full shadow-lg shadow-black/30 hover:bg-white/20 transition-all active:scale-95"
        aria-label="Open Watchlist"
      >
        <List className="w-6 h-6" />
        <span className="sr-only">Open Watchlist</span>
      </button>
    </div>
  );
};

export default AppLayout;
