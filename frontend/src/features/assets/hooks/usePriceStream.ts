import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import useAuthStore from '@store/useAuthStore';
import assetService from '../services/assetService';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const SSE_ENABLED = import.meta.env.PROD || import.meta.env.VITE_ENABLE_SSE === 'true';
const DEV_RELOAD_RECONNECT_MS = 15_000;

function getPriceStreamUrl(token: string): string {
  return `${API_BASE_URL}/assets/events/prices?token=${encodeURIComponent(token)}`;
}

type StreamRefs = {
  es: EventSource | null;
  fallback: ReturnType<typeof setInterval> | null;
  reconnect: ReturnType<typeof setTimeout> | null;
};

/** Keeps the SSE price stream alive for authenticated sessions. */
export function usePriceStream() {
  const queryClient = useQueryClient();
  const token = useAuthStore((state) => state.token);
  const [isConnected, setIsConnected] = useState(false);
  const connRef = useRef<StreamRefs>({ es: null, fallback: null, reconnect: null });

  useEffect(() => {
    if (!token) return;

    void queryClient.prefetchQuery({
      queryKey: ['assets'],
      queryFn: assetService.listAssets,
    });
    void queryClient.prefetchQuery({
      queryKey: ['asset-types'],
      queryFn: assetService.getAssetTypes,
    });

    const clearTimers = () => {
      if (connRef.current.fallback) {
        clearInterval(connRef.current.fallback);
        connRef.current.fallback = null;
      }
      if (connRef.current.reconnect) {
        clearTimeout(connRef.current.reconnect);
        connRef.current.reconnect = null;
      }
    };

    const startFallbackPolling = () => {
      if (connRef.current.fallback) return;
      queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      connRef.current.fallback = setInterval(() => {
        queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
      }, 5 * 60 * 1000);
    };

    const scheduleReconnect = () => {
      if (connRef.current.reconnect) return;
      const delay = import.meta.env.DEV ? DEV_RELOAD_RECONNECT_MS : 5000;
      connRef.current.reconnect = setTimeout(() => {
        connRef.current.reconnect = null;
        connect();
      }, delay);
    };

    const connect = () => {
      if (!SSE_ENABLED) {
        startFallbackPolling();
        return;
      }

      clearTimers();

      const es = new EventSource(getPriceStreamUrl(token));
      connRef.current.es = es;

      es.onopen = () => {
        setIsConnected(true);
      };

      es.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          if (data.type === 'heartbeat') {
            return;
          }

          if (data.type === 'shutdown') {
            setIsConnected(false);
            es.close();
            connRef.current.es = null;
            startFallbackPolling();
            if (import.meta.env.PROD) {
              scheduleReconnect();
            }
            return;
          }

          if (data.type === 'price_update') {
            queryClient.invalidateQueries({ queryKey: ['asset-current-values'] });
          }
        } catch {
          // Ignore malformed events
        }
      };

      es.onerror = () => {
        setIsConnected(false);
        es.close();
        connRef.current.es = null;
        startFallbackPolling();
        scheduleReconnect();
      };
    };

    connect();

    return () => {
      if (connRef.current.es) {
        connRef.current.es.close();
        connRef.current.es = null;
      }
      clearTimers();
    };
  }, [token, queryClient]);

  return { isConnected };
}
