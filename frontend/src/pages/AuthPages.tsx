import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { ArrowRight, Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { NoticeBanner } from '../components/ui/SaathiUI';
import { useApp } from '../services/appContext';

const loginSchema = z.object({
  email: z.string().email('Please enter a valid email address.'),
  password: z.string().min(1, 'Please enter your password.'),
});

type LoginValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login, loadDevPreview, backendReachable } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const nextParam = params.get('next');
  const safeNext = nextParam && nextParam.startsWith('/') && !nextParam.startsWith('//') ? nextParam : '/dashboard';
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  async function onSubmit(values: LoginValues) {
    setServerError(null);
    try {
      await login(values.email.trim(), values.password);
      navigate(safeNext);
    } catch (err) {
      setServerError(describeApiError(err));
    }
  }

  return (
    <PageTransition>
      <div className="max-w-[520px] mx-auto px-4 sm:px-6 py-12 lg:py-16">
        <div className="text-center mb-8">
          <h1 className="heading-xl text-[#0C302A]">Welcome back</h1>
          <p className="text-[16px] text-[#526762] mt-2">
            Sign in to open your family plan, checklist, and contacts.
          </p>
        </div>

        <div className="bg-white border border-[#DCE2DC] rounded-3xl p-6 sm:p-8 shadow-[0_4px_20px_rgba(12,48,42,0.05)]">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
            <div>
              <label htmlFor="login-email" className="block font-semibold text-[14.5px] text-[#0C302A] mb-1.5">
                Email address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                className="input-box"
                placeholder="you@example.com"
                {...register('email')}
              />
              {errors.email && (
                <p className="text-[#B42318] text-[13.5px] mt-1.5">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="login-password" className="block font-semibold text-[14.5px] text-[#0C302A] mb-1.5">
                Password
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  className="input-box pr-12"
                  {...register('password')}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-[#526762] hover:text-[#0C302A] cursor-pointer"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              {errors.password && (
                <p className="text-[#B42318] text-[13.5px] mt-1.5">{errors.password.message}</p>
              )}
            </div>

            {serverError && <NoticeBanner tone="danger">{serverError}</NoticeBanner>}

            <button type="submit" disabled={isSubmitting} className="btn-teal w-full">
              {isSubmitting ? 'Signing in…' : 'Sign in'}
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </form>

          <p className="text-center text-[15px] text-[#526762] mt-6">
            New to Saathi?{' '}
            <Link to="/register" className="text-[#0E4F4A] font-semibold hover:underline">
              Create an account
            </Link>
          </p>
        </div>

        <p className="text-center text-[14px] text-[#526762] mt-6">
          Only looking for safety advice?{' '}
          <Link to="/guides" className="text-[#0E4F4A] font-medium hover:underline">
            Browse safety guides <span className="whitespace-nowrap">without signing in</span>
          </Link>
        </p>

        {/* Subtle, clearly labeled preview option */}
        <details className="mt-8 bg-[#F8F8F6] border border-[#DCE2DC] rounded-2xl p-4 text-[14px] text-[#526762]">
          <summary className="cursor-pointer font-medium text-[#0C302A]">
            Try with sample data (preview only)
          </summary>
          <p className="mt-2 mb-3">
            {backendReachable === false
              ? 'Our server is currently unreachable. Load a clearly labeled sample household to explore the screens.'
              : 'Explore the dashboard with a sample household. Preview changes are not saved to an account.'}
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[38px]"
              onClick={() => {
                loadDevPreview('A');
                navigate('/dashboard');
              }}
            >
              Load Sample A
            </button>
            <button
              type="button"
              className="btn-outline text-[13.5px] py-1.5 px-3.5 min-h-[38px]"
              onClick={() => {
                loadDevPreview('B');
                navigate('/dashboard');
              }}
            >
              Load Sample B
            </button>
          </div>
        </details>
      </div>
    </PageTransition>
  );
}

const registerSchema = z
  .object({
    name: z.string().min(2, 'Please enter your name.'),
    email: z.string().email('Please enter a valid email address.'),
    password: z.string().min(8, 'Use at least 8 characters with a letter and a number.'),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Both passwords must match.',
    path: ['confirmPassword'],
  });

type RegisterValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: registerAccount } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const nextParam = params.get('next');
  const safeNext = nextParam && nextParam.startsWith('/') && !nextParam.startsWith('//') ? nextParam : '/plan/new';
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  async function onSubmit(values: RegisterValues) {
    setServerError(null);
    try {
      await registerAccount(values.name.trim(), values.email.trim(), values.password);
      navigate(safeNext);
    } catch (err) {
      setServerError(describeApiError(err));
    }
  }

  return (
    <PageTransition>
      <div className="max-w-[520px] mx-auto px-4 sm:px-6 py-12 lg:py-16">
        <div className="text-center mb-8">
          <h1 className="heading-xl text-[#0C302A]">Create your account</h1>
          <p className="text-[16px] text-[#526762] mt-2">
            Next, we will help you build a simple emergency plan for your family.
          </p>
        </div>

        <div className="bg-white border border-[#DCE2DC] rounded-3xl p-6 sm:p-8 shadow-[0_4px_20px_rgba(12,48,42,0.05)]">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
            <div>
              <label htmlFor="reg-name" className="block font-semibold text-[14.5px] text-[#0C302A] mb-1.5">
                Your name
              </label>
              <input id="reg-name" type="text" autoComplete="name" className="input-box" placeholder="e.g. Ananya Rao" {...register('name')} />
              {errors.name && <p className="text-[#B42318] text-[13.5px] mt-1.5">{errors.name.message}</p>}
            </div>

            <div>
              <label htmlFor="reg-email" className="block font-semibold text-[14.5px] text-[#0C302A] mb-1.5">
                Email address
              </label>
              <input id="reg-email" type="email" autoComplete="email" className="input-box" placeholder="you@example.com" {...register('email')} />
              {errors.email && <p className="text-[#B42318] text-[13.5px] mt-1.5">{errors.email.message}</p>}
            </div>

            <div>
              <label htmlFor="reg-password" className="block font-semibold text-[14.5px] text-[#0C302A] mb-1.5">
                Create a password
              </label>
              <div className="relative">
                <input
                  id="reg-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  className="input-box pr-12"
                  placeholder="At least 8 characters with a number"
                  {...register('password')}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-[#526762] hover:text-[#0C302A] cursor-pointer"
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              {errors.password && <p className="text-[#B42318] text-[13.5px] mt-1.5">{errors.password.message}</p>}
            </div>

            <div>
              <label htmlFor="reg-confirm" className="block font-semibold text-[14.5px] text-[#0C302A] mb-1.5">
                Confirm password
              </label>
              <input
                id="reg-confirm"
                type={showPassword ? 'text' : 'password'}
                autoComplete="new-password"
                className="input-box"
                {...register('confirmPassword')}
              />
              {errors.confirmPassword && (
                <p className="text-[#B42318] text-[13.5px] mt-1.5">{errors.confirmPassword.message}</p>
              )}
            </div>

            {serverError && <NoticeBanner tone="danger">{serverError}</NoticeBanner>}

            <button type="submit" disabled={isSubmitting} className="btn-teal w-full">
              {isSubmitting ? 'Creating account…' : 'Create account'}
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </form>

          <p className="text-center text-[15px] text-[#526762] mt-6">
            Already have an account?{' '}
            <Link to="/login" className="text-[#0E4F4A] font-semibold hover:underline">
              Sign in
            </Link>
          </p>
        </div>

        <p className="mt-6 flex items-center justify-center gap-2 text-[13.5px] text-[#526762] text-center">
          <ShieldCheck size={16} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
          Your family plans and contacts stay private to your account.
        </p>
      </div>
    </PageTransition>
  );
}
