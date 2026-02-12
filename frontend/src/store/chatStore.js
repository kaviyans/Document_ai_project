import { create } from 'zustand';
import { v4 as uuidv4 } from 'uuid';

const useChatStore = create((set, get) => ({
  messages: [],
  sessionId: null,
  isLoading: false,
  selectedDocuments: [],

  initSession: () => {
    const sessionId = uuidv4();
    set({ sessionId, messages: [] });
    return sessionId;
  },

  addMessage: (message) => {
    set((state) => ({
      messages: [
        ...state.messages,
        {
          id: uuidv4(),
          timestamp: new Date().toISOString(),
          ...message,
        },
      ],
    }));
  },

  updateLastAssistantMessage: (content) => {
    set((state) => {
      const messages = [...state.messages];
      const lastIndex = messages.length - 1;
      if (lastIndex >= 0 && messages[lastIndex].role === 'assistant') {
        messages[lastIndex] = {
          ...messages[lastIndex],
          ...content,
        };
      }
      return { messages };
    });
  },

  setLoading: (isLoading) => set({ isLoading }),

  setSelectedDocuments: (documents) => set({ selectedDocuments: documents }),

  toggleDocumentSelection: (documentId) => {
    set((state) => {
      const selected = state.selectedDocuments.includes(documentId)
        ? state.selectedDocuments.filter((id) => id !== documentId)
        : [...state.selectedDocuments, documentId];
      return { selectedDocuments: selected };
    });
  },

  clearChat: () => {
    const newSessionId = uuidv4();
    set({ messages: [], sessionId: newSessionId });
  },

  reset: () => {
    set({
      messages: [],
      sessionId: null,
      isLoading: false,
      selectedDocuments: [],
    });
  },
}));

export default useChatStore;
