import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { AlertTriangle, ArrowUpRight } from 'lucide-react';
import { describeApiError } from '../api/client';
import { PageTransition } from '../components/MotionPrimitives';
import { useApp } from '../services/appContext';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address.'),
  password: z.string().min(1, 'Password is required.'),
});

type LoginValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login, loadDevPreview, backendReachable } = useApp();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  async function onSubmit(values: LoginValues) {
    setServerError(null);
    try {
      await login(values.email.trim(), values.password);
      navigate('/dashboard');
    } catch (err) {
      setServerError(describeApiError(err));
    }
  }

  return (
    <PageTransition>
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-14 lg:py-24 grid grid-cols-1 lg:grid-cols-12 gap-14 items-start">
        <div className="lg:col-span-5">
          <p className="eyebrow mb-3">Account access</p>
          <h1 className="heading-xl text-[#0C302A] mb-5">
            Welcome <span className="text-[#0E4F4A]">back.</span>
          </h1>
          <p className="text-[#526762] leading-relaxed mb-8">
            Sign in to open your saved household plans, practice history, inventory, and
            expiry dates. Sessions use secure cookies and CSRF protection over relative{' '}
            <code className="text-[0.88rem]">/api/v1</code> endpoints.
          </p>
          <div className="border-t border-[#C9D0C8] pt-6 text-[0.9rem] text-[#526762] space-y-2">
            <p>
              New to Saathi?{' '}
              <Link to="/register" className="text-[#0E4F4A] font-medium underline underline-offset-4">
                Create an account
              </Link>
            </p>
            <p>
              Just need public guidance?{' '}
              <Link to="/guides" className="text-[#0E4F4A] font-medium underline underline-offset-4">
                Browse disaster guides without signing in
              </Link>
            </p>
          </div>
        </div>

        <div className="lg:col-span-7 border-t lg:border-t-0 lg:border-l border-[#C9D0C8] pt-10 lg:pt-0 lg:pl-14">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6 max-w-md" noValidate>
            <div>
              <label htmlFor="login-email" className="eyebrow block mb-1.5">
                Email address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                className="input-editorial"
                placeholder="name@example.com"
                {...register('email')}
              />
              {errors.email && (
                <p className="text-[#9B1C1C] text-[0.83rem] mt-1">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label htmlFor="login-password" className="eyebrow block mb-1.5">
                Password
              </label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                className="input-editorial"
                {...register('password')}
              />
              {errors.password && (
                <p className="text-[#9B1C1C] text-[0.83rem] mt-1">{errors.password.message}</p>
              )}
            </div>

            {serverError && (
              <div className="flex items-start gap-2.5 text-[#9B1C1C] bg-[#FDF2F2] border border-[#C84040]/40 px-4 py-3 rounded-lg text-[0.88rem]" role="alert">
                <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                <span>{serverError}</span>
              </div>
            )}

            <button type="submit" disabled={isSubmitting} className="btn-teal w-full sm:w-auto">
              {isSubmitting ? 'Signing in…' : 'Sign in'}
              <ArrowUpRight size={16} />
            </button>
          </form>

          {/* Explicit Development Preview Option */}
          <div className="mt-12 pt-8 border-t border-[#C9D0C8]">
            <p className="eyebrow mb-2">Development Preview Mode</p>
            <p className="text-[0.88rem] text-[#526762] mb-4 max-w-md">
              {backendReachable === false
                ? 'FastAPI on port 8000 is not reachable right now. Load clearly labeled sample data to demonstrate every screen.'
                : 'Optionally load synthetic sample households without signing into the backend.'}
            </p>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                className="btn-outline text-[0.86rem]"
                onClick={() => {
                  loadDevPreview('A');
                  navigate('/dashboard');
                }}
              >
                Sample Household A (12/12 kit, 3 gaps)
              </button>
              <button
                type="button"
                className="btn-outline text-[0.86rem]"
                onClick={() => {
                  loadDevPreview('B');
                  navigate('/dashboard');
                }}
              >
                Sample Household B
              </button>
            </div>
          </div>
        </div>
      </div>
    </PageTransition>
  );
}

const registerSchema = z
  .object({
    name: z.string().min(2, 'Enter your name.'),
    email: z.string().email('Enter a valid email address.'),
    password: z.string().min(8, 'Use at least 8 characters.'),
    confirmPassword: z.string(),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  });

type RegisterValues = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: registerAccount } = useApp();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) });

  async function onSubmit(values: RegisterValues) {
    setServerError(null);
    try {
      await registerAccount(values.name.trim(), values.email.trim(), values.password);
      navigate('/plan/new');
    } catch (err) {
      setServerError(describeApiError(err));
    }
  }

  return (
    <PageTransition>
      <div className="max-w-[1160px] mx-auto px-4 sm:px-6 lg:px-10 py-14 lg:py-24 grid grid-cols-1 lg:grid-cols-12 gap-14 items-start">
        <div className="lg:col-span-5">
          <p className="eyebrow mb-3">Create account</p>
          <h1 className="heading-xl text-[#0C302A] mb-5">
            Start a calm <span className="text-[#0E4F4A]">family plan.</span>
          </h1>
          <p className="text-[#526762] leading-relaxed mb-6">
            Your family emergency plan, contacts, and inventory remain private to your
            account. Nothing is shared publicly or sold.
          </p>
          <p className="text-[0.9rem] text-[#526762]">
            Already registered?{' '}
            <Link to="/login" className="text-[#0E4F4A] font-medium underline underline-offset-4">
              Sign in here
            </Link>
          </p>
        </div>

        <div className="lg:col-span-7 border-t lg:border-t-0 lg:border-l border-[#C9D0C8] pt-10 lg:pt-0 lg:pl-14">
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-6 max-w-md" noValidate>
            <div>
              <label htmlFor="reg-name" className="eyebrow block mb-1.5">Full name</label>
              <input id="reg-name" type="text" className="input-editorial" {...register('name')} />
              {errors.name && <p className="text-[#9B1C1C] text-[0.83rem] mt-1">{errors.name.message}</p>}
            </div>
            <div>
              <label htmlFor="reg-email" className="eyebrow block mb-1.5">Email address</label>
              <input id="reg-email" type="email" className="input-editorial" {...register('email')} />
              {errors.email && <p className="text-[#9B1C1C] text-[0.83rem] mt-1">{errors.email.message}</p>}
            </div>
            <div>
              <label htmlFor="reg-password" className="eyebrow block mb-1.5">Password (8+ chars)</label>
              <input id="reg-password" type="password" className="input-editorial" {...register('password')} />
              {errors.password && <p className="text-[#9B1C1C] text-[0.83rem] mt-1">{errors.password.message}</p>}
            </div>
            <div>
              <label htmlFor="reg-confirm" className="eyebrow block mb-1.5">Confirm password</label>
              <input id="reg-confirm" type="password" className="input-editorial" {...register('confirmPassword')} />
              {errors.confirmPassword && <p className="text-[#9B1C1C] text-[0.83rem] mt-1">{errors.confirmPassword.message}</p>}
            </div>

            {serverError && (
              <div className="flex items-start gap-2.5 text-[#9B1C1C] bg-[#FDF2F2] border border-[#C84040]/40 px-4 py-3 rounded-lg text-[0.88rem]" role="alert">
                <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                <span>{serverError}</span>
              </div>
            )}

            <button type="submit" disabled={isSubmitting} className="btn-teal">
              {isSubmitting ? 'Creating account…' : 'Create account'}
              <ArrowUpRight size={16} />
            </button>
          </form>
        </div>
      </div>
    </PageTransition>
  );
}
