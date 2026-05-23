import React from 'react';
import AppRoutes from './AppRoutes';
import { Toaster } from 'react-hot-toast';

const App: React.FC = () => {
  return (
    <div className="min-h-screen">
      <AppRoutes />
      <Toaster position="top-right" />
    </div>
  );
};

export default App;

