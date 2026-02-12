import api from './api';

export const documentService = {
  upload: async (file, onProgress = null) => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (onProgress) {
          const percentCompleted = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          onProgress(percentCompleted);
        }
      },
    });

    return response.data;
  },

  getStatus: async (documentId) => {
    const response = await api.get(`/upload/status/${documentId}`);
    return response.data;
  },

  getAll: async (params = {}) => {
    const response = await api.get('/documents', { params });
    return response.data;
  },

  getById: async (documentId) => {
    const response = await api.get(`/documents/${documentId}`);
    return response.data;
  },

  delete: async (documentId) => {
    const response = await api.delete(`/documents/${documentId}`);
    return response.data;
  },

  getPreview: async (documentId, rows = 10) => {
    const response = await api.get(`/documents/${documentId}/preview`, {
      params: { rows },
    });
    return response.data;
  },
};

export default documentService;
