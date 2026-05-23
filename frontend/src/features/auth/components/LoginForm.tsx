import React from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import * as z from 'zod';
import { Loader2 } from 'lucide-react';
import authService from '../services/authService';
import useAuthStore from '@store/useAuthStore';
import { useNavigate, Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import AuthLayout from './AuthLayout';

const loginSchema = z.object({
  username: z.string().min(1, 'Username is required'),
  password: z.string().min(1, 'Password is required'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

const inputCls = 'w-full px-4 py-3 rounded-xl text-sm outline-none focus:ring-1 focus:ring-white/20 transition-colors placeholder:text-neutral-600';
const inputStyle: React.CSSProperties = {
  backgroundColor: 'var(--bg-input)',
  border: '1px solid var(--glass-border)',
  color: 'var(--text-primary)',
};

const LoginForm: React.FC = () => {
  const setAuth = useAuthStore((state: any) => state.setAuth);
  const navigate = useNavigate();
  const [error, setError] = React.useState<string | null>(null);
  const [isLoading, setIsLoading] = React.useState(false);

  const { register, handleSubmit, formState: { errors } } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (data: LoginFormValues) => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await authService.login(data.username, data.password);
      setAuth({ username: data.username }, response.access_token);
      navigate('/');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Login failed. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <AuthLayout
      footer={(
        <>
          No account?{' '}
          <Link to="/register" className="font-medium hover:underline" style={{ color: 'var(--text-secondary)' }}>
            Create one
          </Link>
        </>
      )}
    >
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ type: 'spring', damping: 28, stiffness: 260 }}
        className="w-full rounded-2xl p-6 sm:p-8 shadow-2xl"
        style={{
          backgroundColor: 'var(--bg-surface)',
          border: '1px solid var(--glass-border)',
        }}
      >
        <div className="hidden lg:block mb-6">
          <h1 className="text-2xl font-bold tracking-tight mb-1" style={{ color: 'var(--text-primary)' }}>
            Sign in
          </h1>
          <p className="text-sm" style={{ color: 'var(--text-dimmed)' }}>
            Enter your credentials to continue
          </p>
        </div>

        {error && (
          <div
            className="mb-5 px-4 py-3 rounded-xl text-xs"
            style={{
              backgroundColor: 'rgba(248,113,113,0.10)',
              color: '#f87171',
              border: '1px solid rgba(248,113,113,0.20)',
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="space-y-1.5">
            <label className="block text-[11px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-dimmed)' }}>
              Username
            </label>
            <input
              {...register('username')}
              type="text"
              autoComplete="username"
              placeholder="your_username"
              className={inputCls}
              style={inputStyle}
            />
            {errors.username && <p className="text-xs" style={{ color: '#f87171' }}>{errors.username.message}</p>}
          </div>

          <div className="space-y-1.5">
            <label className="block text-[11px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-dimmed)' }}>
              Password
            </label>
            <input
              {...register('password')}
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              className={inputCls}
              style={inputStyle}
            />
            {errors.password && <p className="text-xs" style={{ color: '#f87171' }}>{errors.password.message}</p>}
          </div>

          <div className="pt-1">
            <button
              type="submit"
              disabled={isLoading}
              className="w-full py-3 rounded-full text-sm font-semibold transition-all disabled:opacity-40 flex items-center justify-center gap-2 hover:opacity-90"
              style={{ backgroundColor: 'var(--text-primary)', color: 'var(--bg-base)' }}
            >
              {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Sign in'}
            </button>
          </div>
        </form>

        <p className="hidden lg:block mt-6 text-center text-xs" style={{ color: 'var(--text-dimmed)' }}>
          No account?{' '}
          <Link to="/register" className="font-medium transition-colors hover:underline" style={{ color: 'var(--text-secondary)' }}>
            Create one
          </Link>
        </p>
      </motion.div>
    </AuthLayout>
  );
};

export default LoginForm;
