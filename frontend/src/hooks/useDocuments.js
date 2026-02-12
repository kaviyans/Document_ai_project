import { useQuery } from '@tanstack/react-query';
import useDocumentStore from '../store/documentStore';
import documentService from '../services/documentService';
import { useEffect } from 'react';

export function useDocuments(params = {}) {
  const { setDocuments, setLoading, setError } = useDocumentStore();

  const query = useQuery({
    queryKey: ['documents', params],
    queryFn: () => documentService.getAll(params),
    refetchInterval: 10000,
  });

  useEffect(() => {
    if (query.data) {
      setDocuments(query.data.documents || []);
    }
  }, [query.data, setDocuments]);

  useEffect(() => {
    setLoading(query.isLoading);
  }, [query.isLoading, setLoading]);

  useEffect(() => {
    if (query.error) {
      setError(query.error.message);
    } else {
      setError(null);
    }
  }, [query.error, setError]);

  return {
    documents: query.data?.documents || [],
    total: query.data?.total || 0,
    isLoading: query.isLoading,
    error: query.error,
    refetch: query.refetch,
  };
}

export default useDocuments;
