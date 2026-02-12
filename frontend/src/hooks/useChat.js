import { useCallback } from 'react';
import { useMutation } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import queryService from '../services/queryService';
import useChatStore from '../store/chatStore';

export function useChat() {
  const {
    messages,
    sessionId,
    isLoading,
    selectedDocuments,
    initSession,
    addMessage,
    updateLastAssistantMessage,
    setLoading,
    clearChat,
  } = useChatStore();

  const queryMutation = useMutation({
    mutationFn: queryService.query,
    onMutate: () => {
      setLoading(true);
      addMessage({
        role: 'assistant',
        content: '',
        isLoading: true,
      });
    },
    onSuccess: (data) => {
      updateLastAssistantMessage({
        content: data.answer,
        isLoading: false,
        confidence: data.confidence,
        source: data.source,
        sources: data.sources || [],
        queryType: data.query_type,
        metadata: data.metadata,
      });
    },
    onError: (error) => {
      const message = error.response?.data?.detail || 'Query failed';
      updateLastAssistantMessage({
        content: `Error: ${message}`,
        isLoading: false,
        isError: true,
      });
      toast.error(message);
    },
    onSettled: () => {
      setLoading(false);
    },
  });

  const sendMessage = useCallback(
    async (query) => {
      if (!query.trim()) return;

      let currentSessionId = sessionId;
      if (!currentSessionId) {
        currentSessionId = initSession();
      }

      addMessage({
        role: 'user',
        content: query,
      });

      await queryMutation.mutateAsync({
        query,
        documentIds: selectedDocuments.length > 0 ? selectedDocuments : null,
        sessionId: currentSessionId,
        includeReasoning: false,
      });
    },
    [sessionId, selectedDocuments, initSession, addMessage, queryMutation]
  );

  const handleClearChat = useCallback(() => {
    clearChat();
    toast.success('Chat cleared');
  }, [clearChat]);

  return {
    messages,
    isLoading,
    sendMessage,
    clearChat: handleClearChat,
    selectedDocuments,
  };
}

export default useChat;
