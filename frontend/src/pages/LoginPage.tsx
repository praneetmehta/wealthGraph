import React from 'react';
import LoginForm from '@features/auth/components/LoginForm';

const LoginPage: React.FC = () => {
  return (
    <div className="min-h-screen flex items-center justify-center px-4 relative overflow-hidden"
         style={{ backgroundColor: 'var(--bg-base)' }}>
      <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] rounded-full blur-[120px] pointer-events-none"
           style={{ backgroundColor: 'rgba(59,130,246,0.07)' }} />
      <div className="absolute bottom-[-10%] right-[-10%] w-[40%] h-[40%] rounded-full blur-[120px] pointer-events-none"
           style={{ backgroundColor: 'rgba(168,85,247,0.07)' }} />
      <div className="relative z-10 w-full max-w-sm">
        <LoginForm />
      </div>
    </div>
  );
};

export default LoginPage;
