/**
 * Firebase Cloud Messaging (Web Push) client integration.
 *
 * Security & Honesty Rules:
 * - Only uses PUBLIC Firebase web app config (VITE_FIREBASE_*).
 * - Never embeds service account credentials or private keys.
 * - Reuses the existing PWA service worker (/sw.js) so there are no conflicting SWs.
 * - Honestly reports unconfigured state when Firebase env vars are absent.
 */

import { adminApi } from '../api/adminClient';

export interface ClientFcmConfigStatus {
  configured: boolean;
  supported: boolean;
  permission: NotificationPermission | 'unsupported';
  missingKeys: string[];
}

function getFirebaseWebConfig() {
  const cfg = {
    apiKey: (import.meta.env.VITE_FIREBASE_API_KEY || '').trim(),
    authDomain: (import.meta.env.VITE_FIREBASE_AUTH_DOMAIN || '').trim(),
    projectId: (import.meta.env.VITE_FIREBASE_PROJECT_ID || '').trim(),
    messagingSenderId: (import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID || '').trim(),
    appId: (import.meta.env.VITE_FIREBASE_APP_ID || '').trim(),
    vapidKey: (import.meta.env.VITE_FIREBASE_VAPID_KEY || '').trim(),
  };
  const missingKeys: string[] = [];
  if (!cfg.apiKey) missingKeys.push('VITE_FIREBASE_API_KEY');
  if (!cfg.projectId) missingKeys.push('VITE_FIREBASE_PROJECT_ID');
  if (!cfg.messagingSenderId) missingKeys.push('VITE_FIREBASE_MESSAGING_SENDER_ID');
  if (!cfg.appId) missingKeys.push('VITE_FIREBASE_APP_ID');
  if (!cfg.vapidKey) missingKeys.push('VITE_FIREBASE_VAPID_KEY');
  return { cfg, missingKeys };
}

export function getClientFcmStatus(): ClientFcmConfigStatus {
  const supported =
    typeof window !== 'undefined' &&
    'Notification' in window &&
    'serviceWorker' in navigator &&
    'PushManager' in window;
  const { missingKeys } = getFirebaseWebConfig();
  return {
    configured: missingKeys.length === 0,
    supported,
    permission: typeof window !== 'undefined' && 'Notification' in window ? Notification.permission : 'unsupported',
    missingKeys,
  };
}

let cachedToken: string | null = null;

function detectDeviceLabel(): string {
  if (typeof navigator === 'undefined') return 'Web browser';
  const ua = navigator.userAgent;
  if (/Android/i.test(ua)) return 'Android browser';
  if (/iPhone|iPad/i.test(ua)) return 'iOS Safari/browser';
  if (/Edg/i.test(ua)) return 'Edge desktop';
  if (/Chrome/i.test(ua)) return 'Chrome desktop';
  if (/Firefox/i.test(ua)) return 'Firefox desktop';
  return 'Web browser';
}

export async function enablePushNotifications(): Promise<{
  ok: boolean;
  status: 'registered' | 'unconfigured' | 'unsupported' | 'denied' | 'error';
  message: string;
  token?: string;
}> {
  const status = getClientFcmStatus();
  if (!status.supported) {
    return {
      ok: false,
      status: 'unsupported',
      message: 'This browser does not support Web Push notifications.',
    };
  }
  if (!status.configured) {
    return {
      ok: false,
      status: 'unconfigured',
      message: `Firebase Web Push is not configured yet. Missing: ${status.missingKeys.join(', ')}.`,
    };
  }

  const permission = await Notification.requestPermission();
  if (permission !== 'granted') {
    return {
      ok: false,
      status: 'denied',
      message: 'Notification permission was denied in your browser settings.',
    };
  }

  try {
    const { cfg } = getFirebaseWebConfig();
    const { initializeApp, getApps, getApp } = await import('firebase/app');
    const { getMessaging, getToken, isSupported } = await import('firebase/messaging');
    if (!(await isSupported())) {
      return {
        ok: false,
        status: 'unsupported',
        message: 'Firebase Messaging is not supported in this browser context (HTTPS required).',
      };
    }

    const app = getApps().length ? getApp() : initializeApp({
      apiKey: cfg.apiKey,
      authDomain: cfg.authDomain || `${cfg.projectId}.firebaseapp.com`,
      projectId: cfg.projectId,
      messagingSenderId: cfg.messagingSenderId,
      appId: cfg.appId,
    });

    // Reuse the existing unified Saathi PWA service worker (/sw.js)
    const swRegistration = await navigator.serviceWorker.register('/sw.js', { scope: '/' });
    await navigator.serviceWorker.ready;

    const messaging = getMessaging(app);
    const token = await getToken(messaging, {
      vapidKey: cfg.vapidKey,
      serviceWorkerRegistration: swRegistration,
    });
    if (!token) {
      return {
        ok: false,
        status: 'error',
        message: 'Firebase did not return a push registration token.',
      };
    }

    cachedToken = token;
    await adminApi.registerPushToken(token, detectDeviceLabel(), 'web');
    return {
      ok: true,
      status: 'registered',
      message: 'Push notifications enabled for this device.',
      token,
    };
  } catch (err) {
    return {
      ok: false,
      status: 'error',
      message: err instanceof Error ? err.message : 'Failed to register push notifications.',
    };
  }
}

export async function disablePushNotifications(): Promise<void> {
  await adminApi.unregisterPushToken(cachedToken || undefined);
  cachedToken = null;
}

export async function listenForegroundMessages(
  onMessageReceived: (payload: {
    title: string;
    body: string;
    notificationId?: string;
    exerciseId?: string;
    url?: string;
  }) => void
): Promise<() => void> {
  const status = getClientFcmStatus();
  if (!status.configured || !status.supported || Notification.permission !== 'granted') {
    return () => undefined;
  }
  try {
    const { cfg } = getFirebaseWebConfig();
    const { initializeApp, getApps, getApp } = await import('firebase/app');
    const { getMessaging, onMessage, isSupported } = await import('firebase/messaging');
    if (!(await isSupported())) return () => undefined;

    const app = getApps().length ? getApp() : initializeApp({
      apiKey: cfg.apiKey,
      authDomain: cfg.authDomain || `${cfg.projectId}.firebaseapp.com`,
      projectId: cfg.projectId,
      messagingSenderId: cfg.messagingSenderId,
      appId: cfg.appId,
    });
    const messaging = getMessaging(app);
    const unsubscribe = onMessage(messaging, (payload) => {
      const notifId = payload.data?.notificationId;
      if (notifId) {
        // Honest device acknowledgement only when the browser app actually received it
        void adminApi.ackPush(notifId).catch(() => undefined);
      }
      onMessageReceived({
        title: payload.notification?.title || 'SIMULATION — Saathi Exercise',
        body: payload.notification?.body || '',
        notificationId: notifId,
        exerciseId: payload.data?.exerciseId,
        url: payload.data?.url,
      });
    });
    return unsubscribe;
  } catch {
    return () => undefined;
  }
}
