import api from './api';

export const queryService = {
  query: async ({ query, documentIds = null, sessionId = null, includeReasoning = false }) => {
    const response = await api.post('/query', {
      query,
      document_ids: documentIds,
      session_id: sessionId,
      include_reasoning: includeReasoning,
    });
    return response.data;
  },

  queryText: async ({ query, documentIds = null, sessionId = null }) => {
    const response = await api.post('/query/text', {
      query,
      document_ids: documentIds,
      session_id: sessionId,
    });
    return response.data;
  },

  queryData: async ({ query, documentIds, sessionId = null }) => {
    const response = await api.post('/query/data', {
      query,
      document_ids: documentIds,
      session_id: sessionId,
    });
    return response.data;
  },
};

export default queryService;
