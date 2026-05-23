import React from 'react';
import portfolioChatService, {
  type ChatMessage,
  type ChatOpenProgress,
  type PortfolioChatSession,
} from '../services/portfolioChatService';
import useDisplayCurrencyStore from '@store/useDisplayCurrencyStore';
import useAiModelStore from '@store/useAiModelStore';

const SESSION_STORAGE_KEY = 'portfolio_chat_session_id';
const SESSION_MODEL_KEY = 'portfolio_chat_model';

export type ModelLoadState = 'unknown' | 'unloaded' | 'loading' | 'loaded' | 'unloading';

export function usePortfolioChat() {
  const displayCurrency = useDisplayCurrencyStore((s) => s.displayCurrency);
  const selectedModel = useAiModelStore((s) => s.dailyBriefModel);
  const [isPanelOpen, setIsPanelOpen] = React.useState(false);
  const [session, setSession] = React.useState<PortfolioChatSession | null>(null);
  const [messages, setMessages] = React.useState<ChatMessage[]>([]);
  const [isOpening, setIsOpening] = React.useState(false);
  const [openProgress, setOpenProgress] = React.useState<ChatOpenProgress | null>(null);
  const [openingPreview, setOpeningPreview] = React.useState('');
  const [isStreaming, setIsStreaming] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [draft, setDraft] = React.useState('');
  const [modelLoadState, setModelLoadState] = React.useState<ModelLoadState>('unknown');

  const refreshModelStatus = React.useCallback(async (): Promise<boolean> => {
    try {
      const status = await portfolioChatService.getModelStatus(selectedModel);
      setModelLoadState(status.loaded ? 'loaded' : 'unloaded');
      return status.loaded;
    } catch {
      setModelLoadState('unknown');
      return false;
    }
  }, [selectedModel]);

  const ensureModelLoaded = React.useCallback(async (showProgress = false): Promise<boolean> => {
    if (await refreshModelStatus()) {
      return true;
    }

    setModelLoadState('loading');
    setError(null);
    if (showProgress) {
      setOpenProgress({
        phase: 'warming',
        progress: 20,
        message: `Loading ${selectedModel} into memory…`,
        model: selectedModel,
      });
    }
    try {
      await portfolioChatService.warmModelStream(selectedModel, (p) => {
        if (showProgress) setOpenProgress(p);
      });
      setModelLoadState('loaded');
      return true;
    } catch (e) {
      setModelLoadState('unloaded');
      setError(e instanceof Error ? e.message : 'Could not load model');
      return false;
    } finally {
      if (showProgress) setOpenProgress(null);
    }
  }, [selectedModel, refreshModelStatus]);

  const loadModel = React.useCallback(async (showProgress = false) => {
    await ensureModelLoaded(showProgress);
  }, [ensureModelLoaded]);

  const unloadModel = React.useCallback(async () => {
    setModelLoadState('unloading');
    setError(null);
    try {
      await portfolioChatService.unloadModel(selectedModel);
      setModelLoadState('unloaded');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not unload model');
      await refreshModelStatus();
    }
  }, [selectedModel, refreshModelStatus]);

  const openNewSession = React.useCallback(async (warm: boolean) => {
    setOpeningPreview('');
    setOpenProgress({
      phase: 'portfolio',
      progress: 4,
      message: 'Starting portfolio chat…',
      model: selectedModel,
    });

    const next = await portfolioChatService.openSessionStream(
      displayCurrency,
      selectedModel,
      {
        onProgress: setOpenProgress,
        onOpeningToken: (token) => {
          setOpeningPreview((prev) => prev + token);
        },
      },
      warm,
    );

    sessionStorage.setItem(SESSION_STORAGE_KEY, next.session_id);
    sessionStorage.setItem(SESSION_MODEL_KEY, selectedModel);
    setSession(next);
    setMessages(next.messages);
    setOpeningPreview('');
    setOpenProgress(null);
    await refreshModelStatus();
  }, [displayCurrency, selectedModel, refreshModelStatus]);

  const beginChat = React.useCallback(async () => {
    setIsOpening(true);
    setError(null);
    try {
      const existingId = sessionStorage.getItem(SESSION_STORAGE_KEY);
      const storedModel = sessionStorage.getItem(SESSION_MODEL_KEY);
      const modelChanged = storedModel && storedModel !== selectedModel;

      if (existingId && !modelChanged) {
        try {
          const restored = await portfolioChatService.getSession(existingId);
          if (restored.messages.length > 0) {
            setSession(restored);
            setMessages(restored.messages);
            await ensureModelLoaded(true);
            return;
          }
        } catch {
          // fall through to new session
        }
      }

      await openNewSession(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not start chat');
      setOpenProgress(null);
    } finally {
      setIsOpening(false);
    }
  }, [selectedModel, ensureModelLoaded, openNewSession]);

  const openPanel = React.useCallback(async () => {
    setIsPanelOpen(true);
    if (!session) {
      await beginChat();
    } else if (modelLoadState !== 'loaded' && modelLoadState !== 'loading') {
      await ensureModelLoaded(true);
    } else {
      await refreshModelStatus();
    }
  }, [session, beginChat, ensureModelLoaded, modelLoadState, refreshModelStatus]);

  const closePanel = React.useCallback(() => {
    setIsPanelOpen(false);
  }, []);

  const sendMessage = React.useCallback(async () => {
    const text = draft.trim();
    if (!text || !session?.session_id || isStreaming) return;

    if (modelLoadState !== 'loaded') {
      const ready = await ensureModelLoaded(false);
      if (!ready) return;
    }

    const optimistic: ChatMessage = {
      id: `local-${Date.now()}`,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    const assistantId = `assistant-${Date.now()}`;
    setDraft('');
    setMessages((prev) => [
      ...prev,
      optimistic,
      { id: assistantId, role: 'assistant', content: '', created_at: new Date().toISOString() },
    ]);
    setIsStreaming(true);
    setError(null);

    try {
      await portfolioChatService.sendMessageStream(
        session.session_id,
        text,
        (token) => {
          setMessages((prev) => prev.map((m) => (
            m.id === assistantId ? { ...m, content: m.content + token } : m
          )));
        },
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Message failed');
      setMessages((prev) => prev.filter((m) => m.id !== assistantId));
    } finally {
      setIsStreaming(false);
    }
  }, [draft, session?.session_id, isStreaming, modelLoadState, ensureModelLoaded]);

  React.useEffect(() => {
    void refreshModelStatus();
  }, [refreshModelStatus]);

  const resetChat = React.useCallback(async () => {
    sessionStorage.removeItem(SESSION_STORAGE_KEY);
    sessionStorage.removeItem(SESSION_MODEL_KEY);
    setSession(null);
    setMessages([]);
    setIsOpening(true);
    setError(null);
    try {
      await openNewSession(modelLoadState === 'loaded');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not start chat');
      setOpenProgress(null);
    } finally {
      setIsOpening(false);
    }
  }, [openNewSession, modelLoadState]);

  return {
    isPanelOpen,
    openPanel,
    closePanel,
    loadModel,
    unloadModel,
    modelLoadState,
    session,
    messages,
    draft,
    setDraft,
    isOpening,
    openProgress,
    openingPreview,
    isStreaming,
    error,
    sendMessage,
    resetChat,
    selectedModel,
  };
}

export default usePortfolioChat;
