import { useState, useCallback } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import documentService from '../services/documentService';
import useDocumentStore from '../store/documentStore';

export function useUpload() {
  const [uploadProgress, setUploadProgress] = useState({});
  const queryClient = useQueryClient();
  const addDocument = useDocumentStore((state) => state.addDocument);

  const uploadMutation = useMutation({
    mutationFn: ({ file, onProgress }) =>
      documentService.upload(file, onProgress),
    onSuccess: (data) => {
      if (data.success) {
        addDocument({
          id: data.document_id,
          filename: data.filename,
          file_type: data.file_type,
          file_size: data.file_size,
          status: data.status,
        });
        queryClient.invalidateQueries(['documents']);
        toast.success(`${data.filename} uploaded successfully`);
      }
    },
    onError: (error) => {
      const message = error.response?.data?.detail || 'Upload failed';
      toast.error(message);
    },
  });

  const uploadFile = useCallback(
    async (file) => {
      const fileId = `upload-${Date.now()}`;
      setUploadProgress((prev) => ({ ...prev, [fileId]: 0 }));

      try {
        const result = await uploadMutation.mutateAsync({
          file,
          onProgress: (progress) => {
            setUploadProgress((prev) => ({ ...prev, [fileId]: progress }));
          },
        });

        setUploadProgress((prev) => {
          const newState = { ...prev };
          delete newState[fileId];
          return newState;
        });

        return result;
      } catch (error) {
        setUploadProgress((prev) => {
          const newState = { ...prev };
          delete newState[fileId];
          return newState;
        });
        throw error;
      }
    },
    [uploadMutation]
  );

  const uploadFiles = useCallback(
    async (files) => {
      const results = [];
      for (const file of files) {
        try {
          const result = await uploadFile(file);
          results.push({ success: true, file, result });
        } catch (error) {
          results.push({ success: false, file, error });
        }
      }
      return results;
    },
    [uploadFile]
  );

  return {
    uploadFile,
    uploadFiles,
    uploadProgress,
    isUploading: uploadMutation.isPending,
  };
}

export default useUpload;
