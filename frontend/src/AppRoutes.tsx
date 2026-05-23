import React from 'react';
import { Routes, Route, Navigate, useLocation, useNavigate } from 'react-router-dom';
import AppLayout from '@components/layout/AppLayout';
import AssetsPage from '@pages/AssetsPage';
import TodayPage from '@pages/TodayPage';
import AnalyticsPage from '@pages/AnalyticsPage';
import SimulationPage from '@pages/SimulationPage';
import NewsPage from '@pages/NewsPage';
import ProfilePage from '@pages/ProfilePage';
import SnapshotsPage from '@pages/SnapshotsPage';
import WelcomePage from '@pages/WelcomePage';
import LoginForm from '@features/auth/components/LoginForm';
import RegisterForm from '@features/auth/components/RegisterForm';
import useAuthStore from '@store/useAuthStore';
import ProtectedRoute from '@components/shared/ProtectedRoute';

const AppRoutes: React.FC = () => {
  const { isAuthenticated } = useAuthStore();
  const location = useLocation();
  const navigate = useNavigate();

  /* Redirect unknown protected paths to home */
  React.useEffect(() => {
    if (isAuthenticated) {
      const path = location.pathname;
      const allowed = ['/', '/wealth', '/analytics', '/simulation', '/news', '/profile', '/snapshots'];
      if (!allowed.includes(path)) {
        navigate('/', { replace: true });
      }
    }
  }, [isAuthenticated, location.pathname, navigate]);

  if (!isAuthenticated) {
    return (
      <Routes>
        <Route path="/welcome" element={<WelcomePage />} />
        <Route path="/login" element={<LoginForm />} />
        <Route path="/register" element={<RegisterForm />} />
        <Route path="*" element={<Navigate to="/welcome" />} />
      </Routes>
    );
  }

  const path = location.pathname;
  const showToday = path === '/';
  const showWealth = path === '/wealth';
  const showAnalytics = path === '/analytics';
  const showSimulation = path === '/simulation';
  const showNews = path === '/news';
  const showProfile = path === '/profile';
  const showSnapshots = path === '/snapshots';

  return (
    <ProtectedRoute>
      <AppLayout>
        {showToday && <TodayPage />}
        {showWealth && <AssetsPage />}
        {showAnalytics && <AnalyticsPage />}
        {showSimulation && <SimulationPage />}
        {showNews && <NewsPage />}
        {showProfile && <ProfilePage />}
        {showSnapshots && <SnapshotsPage />}
      </AppLayout>
    </ProtectedRoute>
  );
};

export default AppRoutes;


