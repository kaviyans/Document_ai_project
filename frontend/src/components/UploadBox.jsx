import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, File, X, CheckCircle, AlertCircle, Loader2 } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import clsx from 'clsx';
import useUpload from '../hooks/useUpload';

const ACCEPTED_FILE_TYPES = {
  'application/pdf': ['.pdf'],
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  'text/plain': ['.txt'],
  'text/csv': ['.csv'],
  'application/vnd.ms-excel': ['.xls'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
};

const MAX_FILE_SIZE = 50 * 1024 * 1024;

export default function UploadBox({ onUploadComplete }) {
  const { uploadFiles, uploadProgress, isUploading } = useUpload();
  const [files, setFiles] = useState([]);

  const onDrop = useCallback(
    async (acceptedFiles) => {
      const newFiles = acceptedFiles.map((file) => ({
        file,
        id: `${file.name}-${Date.now()}`,
        status: 'pending',
        progress: 0,
      }));

      setFiles((prev) => [...prev, ...newFiles]);

      const results = await uploadFiles(acceptedFiles);

      setFiles((prev) =>
        prev.map((f) => {
          const result = results.find((r) => r.file.name === f.file.name);
          if (result) {
            return {
              ...f,
              status: result.success ? 'success' : 'error',
              error: result.error?.response?.data?.detail,
              documentId: result.result?.document_id,
            };
          }
          return f;
        })
      );

      if (onUploadComplete) {
        onUploadComplete(results);
      }
    },
    [uploadFiles, onUploadComplete]
  );

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: ACCEPTED_FILE_TYPES,
    maxSize: MAX_FILE_SIZE,
    disabled: isUploading,
  });

  const removeFile = (fileId) => {
    setFiles((prev) => prev.filter((f) => f.id !== fileId));
  };

  const getFileIcon = (filename) => {
    const ext = filename.split('.').pop()?.toLowerCase();
    const colors = {
      pdf: 'text-red-500',
      docx: 'text-blue-500',
      txt: 'text-surface-500',
      csv: 'text-green-600',
      xls: 'text-green-600',
      xlsx: 'text-green-600',
    };
    return colors[ext] || 'text-surface-400';
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  return (
    <div className="w-full space-y-3">
      <div
        {...getRootProps()}
        className={clsx(
          'relative border-2 border-dashed rounded-lg p-6 transition-all cursor-pointer',
          'flex flex-col items-center justify-center gap-3',
          isDragActive && !isDragReject && 'border-primary-400 bg-primary-50',
          isDragReject && 'border-red-400 bg-red-50',
          !isDragActive && 'border-surface-300 hover:border-surface-400 bg-surface-50',
          isUploading && 'pointer-events-none opacity-50'
        )}
      >
        <input {...getInputProps()} />
        
        <div className={clsx(
          'w-10 h-10 rounded-full flex items-center justify-center transition-colors',
          isDragActive ? 'bg-primary-100' : 'bg-surface-100'
        )}>
          <Upload className={clsx(
            'w-5 h-5',
            isDragActive ? 'text-primary-600' : 'text-surface-400'
          )} />
        </div>

        <div className="text-center">
          <p className="text-sm font-medium text-surface-700">
            {isDragActive
              ? isDragReject
                ? 'Invalid file type'
                : 'Drop files here'
              : 'Drag & drop files here'}
          </p>
          <p className="text-xs text-surface-400 mt-0.5">
            or click to browse
          </p>
        </div>

        <div className="flex flex-wrap justify-center gap-1.5 mt-1">
          {['PDF', 'DOCX', 'TXT', 'CSV', 'XLS', 'XLSX'].map((type) => (
            <span
              key={type}
              className="px-1.5 py-0.5 text-[10px] font-medium rounded bg-surface-100 text-surface-500 border border-surface-200"
            >
              {type}
            </span>
          ))}
        </div>

        <p className="text-[10px] text-surface-400">
          Max 50MB per file
        </p>
      </div>

      <AnimatePresence>
        {files.length > 0 && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="space-y-1.5"
          >
            {files.map((fileItem) => (
              <motion.div
                key={fileItem.id}
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, x: -10 }}
                className="flex items-center gap-3 p-2.5 bg-surface-50 rounded-md border border-surface-200"
              >
                <File className={clsx('w-4 h-4', getFileIcon(fileItem.file.name))} />
                
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium text-surface-700 truncate">
                    {fileItem.file.name}
                  </p>
                  <p className="text-[10px] text-surface-400">
                    {formatFileSize(fileItem.file.size)}
                  </p>
                </div>

                {fileItem.status === 'pending' && (
                  <Loader2 className="w-4 h-4 text-primary-500 animate-spin" />
                )}
                
                {fileItem.status === 'success' && (
                  <CheckCircle className="w-4 h-4 text-green-500" />
                )}
                
                {fileItem.status === 'error' && (
                  <div className="flex items-center gap-1.5">
                    <AlertCircle className="w-4 h-4 text-red-500" />
                    <span className="text-[10px] text-red-500">{fileItem.error || 'Failed'}</span>
                  </div>
                )}

                <button
                  onClick={() => removeFile(fileItem.id)}
                  className="p-1 text-surface-400 hover:text-surface-600 transition-colors"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </motion.div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
