import { useState, useMemo } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  FileText,
  FileSpreadsheet,
  File,
  Trash2,
  Eye,
  CheckCircle,
  Clock,
  AlertCircle,
  Loader2,
  Search,
  Filter,
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { format } from 'date-fns';
import clsx from 'clsx';
import toast from 'react-hot-toast';
import documentService from '../services/documentService';
import useChatStore from '../store/chatStore';

const FILE_ICONS = {
  pdf: { icon: FileText, color: 'text-red-500' },
  docx: { icon: FileText, color: 'text-blue-500' },
  txt: { icon: FileText, color: 'text-surface-500' },
  csv: { icon: FileSpreadsheet, color: 'text-green-600' },
  xls: { icon: FileSpreadsheet, color: 'text-green-600' },
  xlsx: { icon: FileSpreadsheet, color: 'text-green-600' },
};

const STATUS_ICONS = {
  pending: { icon: Clock, color: 'text-amber-500' },
  processing: { icon: Loader2, color: 'text-blue-500', animate: true },
  completed: { icon: CheckCircle, color: 'text-green-600' },
  failed: { icon: AlertCircle, color: 'text-red-500' },
};

export default function DocumentList({ documents, isLoading, onRefresh }) {
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [selectedDocument, setSelectedDocument] = useState(null);
  
  const queryClient = useQueryClient();
  const { selectedDocuments, toggleDocumentSelection } = useChatStore();

  const deleteMutation = useMutation({
    mutationFn: documentService.delete,
    onSuccess: () => {
      queryClient.invalidateQueries(['documents']);
      toast.success('Document deleted');
    },
    onError: (error) => {
      toast.error(error.response?.data?.detail || 'Delete failed');
    },
  });

  const filteredDocuments = useMemo(() => {
    return documents.filter((doc) => {
      const matchesSearch =
        !searchQuery ||
        doc.filename.toLowerCase().includes(searchQuery.toLowerCase());
      const matchesStatus =
        statusFilter === 'all' || doc.status === statusFilter;
      return matchesSearch && matchesStatus;
    });
  }, [documents, searchQuery, statusFilter]);

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getFileIcon = (fileType) => {
    const config = FILE_ICONS[fileType] || { icon: File, color: 'text-surface-400' };
    return config;
  };

  const getStatusIcon = (status) => {
    return STATUS_ICONS[status] || STATUS_ICONS.pending;
  };

  const handleDelete = async (documentId, e) => {
    e.stopPropagation();
    if (confirm('Are you sure you want to delete this document?')) {
      deleteMutation.mutate(documentId);
    }
  };

  const handleSelect = (documentId) => {
    toggleDocumentSelection(documentId);
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 text-primary-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-col sm:flex-row gap-2">
        <div className="flex-1 relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-surface-400" />
          <input
            type="text"
            placeholder="Search documents..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 bg-surface-50 border border-surface-200 rounded-md text-sm text-surface-800 placeholder-surface-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
          />
        </div>
        <div className="flex items-center gap-2">
          <Filter className="w-3.5 h-3.5 text-surface-400" />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 bg-surface-50 border border-surface-200 rounded-md text-sm text-surface-700 focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="all">All Status</option>
            <option value="pending">Pending</option>
            <option value="processing">Processing</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
          </select>
        </div>
      </div>

      {selectedDocuments.length > 0 && (
        <div className="px-3 py-2 bg-primary-50 border border-primary-100 rounded-md">
          <p className="text-xs text-primary-700 font-medium">
            {selectedDocuments.length} document{selectedDocuments.length > 1 ? 's' : ''} selected for querying
          </p>
        </div>
      )}

      {filteredDocuments.length === 0 ? (
        <div className="text-center py-10">
          <FileText className="w-10 h-10 text-surface-300 mx-auto mb-3" />
          <p className="text-sm text-surface-400">
            {documents.length === 0
              ? 'No documents uploaded yet'
              : 'No documents match your search'}
          </p>
        </div>
      ) : (
        <div className="space-y-1.5">
          <AnimatePresence>
            {filteredDocuments.map((doc) => {
              const fileIcon = getFileIcon(doc.file_type);
              const statusIcon = getStatusIcon(doc.status);
              const FileIconComponent = fileIcon.icon;
              const StatusIconComponent = statusIcon.icon;
              const isSelected = selectedDocuments.includes(doc.id);

              return (
                <motion.div
                  key={doc.id}
                  layout
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, x: -10 }}
                  className={clsx(
                    'flex items-center gap-3 p-3 rounded-md border transition-all cursor-pointer',
                    isSelected
                      ? 'border-primary-300 bg-primary-50 ring-1 ring-primary-200'
                      : 'border-surface-200 bg-surface-50 hover:bg-surface-100'
                  )}
                  onClick={() => handleSelect(doc.id)}
                >
                  <div
                    className={clsx(
                      'w-4 h-4 rounded border-2 flex items-center justify-center transition-colors',
                      isSelected
                        ? 'bg-primary-600 border-primary-600'
                        : 'border-surface-300'
                    )}
                  >
                    {isSelected && <CheckCircle className="w-2.5 h-2.5 text-white" />}
                  </div>

                  <div className={clsx('p-1.5 rounded bg-white border border-surface-200', fileIcon.color)}>
                    <FileIconComponent className="w-4 h-4" />
                  </div>

                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium text-surface-800 truncate">{doc.filename}</p>
                    <div className="flex items-center gap-2 text-[11px] text-surface-400 mt-0.5">
                      <span>{formatFileSize(doc.file_size)}</span>
                      <span>&middot;</span>
                      <span>{doc.file_type.toUpperCase()}</span>
                      <span>&middot;</span>
                      <span>{doc.file_type.toUpperCase()}</span>
                      {doc.created_at && (
                        <>
                          <span>&middot;</span>
                          <span>{format(new Date(doc.created_at), 'MMM d, yyyy')}</span>
                        </>
                      )}
                    </div>
                    {doc.is_structured && (doc.row_count || doc.column_count) && (
                      <p className="text-[10px] text-surface-400 mt-0.5">
                        {doc.row_count} rows &times; {doc.column_count} columns
                      </p>
                    )}
                  </div>

                  <div className={clsx('flex items-center gap-1', statusIcon.color)}>
                    <StatusIconComponent
                      className={clsx('w-3.5 h-3.5', statusIcon.animate && 'animate-spin')}
                    />
                    <span className="text-[11px] font-medium capitalize">{doc.status}</span>
                  </div>

                  <div className="flex items-center gap-0.5">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedDocument(doc);
                      }}
                      className="p-1.5 text-surface-400 hover:text-surface-600 hover:bg-surface-100 rounded-md transition-colors"
                      title="Preview"
                    >
                      <Eye className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={(e) => handleDelete(doc.id, e)}
                      className="p-1.5 text-surface-400 hover:text-red-500 hover:bg-red-50 rounded-md transition-colors"
                      title="Delete"
                      disabled={deleteMutation.isPending}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
