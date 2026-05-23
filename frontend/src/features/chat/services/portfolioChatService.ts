import api from '@api/apiClient';
import type { AxiosResponse } from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

export interface PortfolioChatSession {
  session_id: string;
  model: string;
  currency: string;
  model_available: boolean;
  status_message?: string | null;
  messages: ChatMessage[];
  portfolio_summary: {
    net_worth?: number;
    holdings_count?: number;
    investment_return_pct?: number;
    currency?: string;
  };
}

export interface ChatModelStatus {
  model: string;
  loaded: boolean;
  loaded_models: string[];
}

export interface ChatOpenProgress {
  phase: string;
  progress: number;
  message: string;
  highlight?: string;
  model?: string;
}

type SseHandlers = {
  onProgress?: (progress: ChatOpenProgress) => void;
  onOpeningToken?: (token: string) => void;
  onToken?: (token: string) => void;
};

async function readSseStream<T>(
  response: Response,
  handlers: SseHandlers,
): Promise<T> {
  if (!response.ok) {
    let detail = 'Chat request failed';
    try {
      const body = await response.json() as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }

  const reader = response.body?.getReader();
  if (!reader) throw new Error('No response body');

  const decoder = new TextDecoder();
  let buffer = '';
  let result: T | undefined;
  let sawComplete = false;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split('\n\n');
    buffer = parts.pop() ?? '';

    for (const part of parts) {
      const line = part.split('\n').find((l) => l.startsWith('data: '));
      if (!line) continue;
      const payload = JSON.parse(line.slice(6)) as Record<string, unknown>;

      if (payload.type === 'progress') {
        handlers.onProgress?.({
          phase: String(payload.phase ?? ''),
          progress: Number(payload.progress ?? 0),
          message: String(payload.message ?? ''),
          highlight: payload.highlight != null ? String(payload.highlight) : undefined,
          model: payload.model != null ? String(payload.model) : undefined,
        });
      }
      if (payload.type === 'opening_token' && payload.content) {
        handlers.onOpeningToken?.(String(payload.content));
      }
      if (payload.type === 'token' && payload.content) {
        handlers.onToken?.(String(payload.content));
      }
      if (payload.type === 'complete') {
        sawComplete = true;
        if (payload.data !== undefined) {
          result = payload.data as T;
        }
      }
      if (payload.type === 'error') {
        throw new Error(String(payload.message ?? 'Chat failed'));
      }
    }
  }

  if (!sawComplete) {
    throw new Error('Stream ended before completion');
  }
  return result as T;
}


async function readSseStreamVoid(
  response: Response,
  handlers: SseHandlers,
): Promise<void> {
  await readSseStream<Record<string, never>>(response, handlers);
}

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem('auth_token');
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

const portfolioChatService = {
  openSession: async (displayCurrency?: string, model?: string): Promise<PortfolioChatSession> => {
    const response: AxiosResponse<PortfolioChatSession> = await api.post('/chat/sessions', {
      display_currency: displayCurrency,
      model,
    });
    return response.data;
  },

  openSessionStream: async (
    displayCurrency: string | undefined,
    model: string | undefined,
    handlers: SseHandlers,
    warm = true,
  ): Promise<PortfolioChatSession> => {
    const response = await fetch(`${API_BASE_URL}/chat/sessions/stream`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({
        display_currency: displayCurrency,
        model,
        warm,
      }),
    });
    return readSseStream<PortfolioChatSession>(response, handlers);
  },

  getModelStatus: async (model?: string): Promise<ChatModelStatus> => {
    const response: AxiosResponse<ChatModelStatus> = await api.get('/chat/model/status', {
      params: model ? { model } : undefined,
    });
    return response.data;
  },

  getSession: async (sessionId: string): Promise<PortfolioChatSession> => {
    const response: AxiosResponse<PortfolioChatSession> = await api.get(`/chat/sessions/${sessionId}`);
    return response.data;
  },

  warmModel: async (model?: string): Promise<void> => {
    await api.post('/chat/warm', { model });
  },

  warmModelStream: async (model: string | undefined, onProgress: (p: ChatOpenProgress) => void): Promise<void> => {
    const response = await fetch(`${API_BASE_URL}/chat/warm/stream`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ model }),
    });
    await readSseStreamVoid(response, { onProgress });
  },

  unloadModel: async (model?: string): Promise<void> => {
    await api.post('/chat/unload', { model });
  },

  sendMessageStream: async (
    sessionId: string,
    message: string,
    onToken: (token: string) => void,
  ): Promise<string> => {
    const response = await fetch(`${API_BASE_URL}/chat/sessions/${sessionId}/messages/stream`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({ message }),
    });

    if (!response.ok) {
      let detail = 'Chat request failed';
      try {
        const body = await response.json() as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }

    const reader = response.body?.getReader();
    if (!reader) throw new Error('No response body');

    const decoder = new TextDecoder();
    let buffer = '';
    let full = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split('\n\n');
      buffer = parts.pop() ?? '';

      for (const part of parts) {
        const line = part.split('\n').find((l) => l.startsWith('data: '));
        if (!line) continue;
        const payload = JSON.parse(line.slice(6)) as {
          type: string;
          content?: string;
          message?: string;
        };
        if (payload.type === 'token' && payload.content) {
          full += payload.content;
          onToken(payload.content);
        }
        if (payload.type === 'complete' && payload.content) {
          full = payload.content;
        }
        if (payload.type === 'error') {
          throw new Error(payload.message ?? 'Chat failed');
        }
      }
    }

    return full;
  },
};

export default portfolioChatService;
