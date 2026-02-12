import { create } from 'zustand';

const useDocumentStore = create((set, get) => ({
  documents: [],
  isLoading: false,
  error: null,

  setDocuments: (documents) => set({ documents }),

  addDocument: (document) => {
    set((state) => ({
      documents: [...state.documents, document],
    }));
  },

  updateDocument: (documentId, updates) => {
    set((state) => ({
      documents: state.documents.map((doc) =>
        doc.id === documentId ? { ...doc, ...updates } : doc
      ),
    }));
  },

  removeDocument: (documentId) => {
    set((state) => ({
      documents: state.documents.filter((doc) => doc.id !== documentId),
    }));
  },

  setLoading: (isLoading) => set({ isLoading }),

  setError: (error) => set({ error }),

  getDocumentById: (documentId) => {
    return get().documents.find((doc) => doc.id === documentId);
  },

  getDocumentsByType: (fileType) => {
    return get().documents.filter((doc) => doc.file_type === fileType);
  },

  getStructuredDocuments: () => {
    return get().documents.filter((doc) => doc.is_structured);
  },

  getTextDocuments: () => {
    return get().documents.filter((doc) => !doc.is_structured);
  },
}));

export default useDocumentStore;
