import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X, Table, FileText, Loader2, ChevronLeft, ChevronRight } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import clsx from 'clsx';
import documentService from '../services/documentService';

export default function DataPreview({ documentId, onClose }) {
  const [currentPage, setCurrentPage] = useState(0);
  const rowsPerPage = 10;

  const { data, isLoading, error } = useQuery({
    queryKey: ['document-preview', documentId],
    queryFn: () => documentService.getPreview(documentId, 100),
    enabled: !!documentId,
  });

  if (!documentId) return null;

  const totalPages = data?.preview
    ? Math.ceil(data.preview.length / rowsPerPage)
    : 0;

  const paginatedData = data?.preview?.slice(
    currentPage * rowsPerPage,
    (currentPage + 1) * rowsPerPage
  );

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-sm p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.97, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.97, opacity: 0 }}
          className="bg-white rounded-xl shadow-xl w-full max-w-5xl max-h-[80vh] overflow-hidden border border-surface-200"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="flex items-center justify-between px-5 py-3.5 border-b border-surface-200">
            <div className="flex items-center gap-2.5">
              {data?.type === 'structured' ? (
                <Table className="w-4 h-4 text-green-600" />
              ) : (
                <FileText className="w-4 h-4 text-blue-500" />
              )}
              <h2 className="text-sm font-semibold text-surface-800">Document Preview</h2>
            </div>
            <button
              onClick={onClose}
              className="p-1.5 text-surface-400 hover:text-surface-600 hover:bg-surface-100 rounded-md transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="p-5 overflow-auto max-h-[calc(80vh-8rem)]">
            {isLoading ? (
              <div className="flex items-center justify-center h-64">
                <Loader2 className="w-6 h-6 text-primary-500 animate-spin" />
              </div>
            ) : error ? (
              <div className="text-center py-8 text-red-500 text-sm">
                Failed to load preview
              </div>
            ) : data?.type === 'structured' ? (
              <div className="space-y-3">
                <div className="flex gap-3 text-xs text-surface-500">
                  <span>{data.row_count} rows</span>
                  <span>&middot;</span>
                  <span>{data.columns?.length} columns</span>
                </div>

                <div className="overflow-x-auto border border-surface-200 rounded-lg">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-surface-200">
                        {data.columns?.map((col, index) => (
                          <th
                            key={index}
                            className="px-3 py-2.5 text-left text-xs font-semibold text-surface-700 bg-surface-50"
                          >
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {paginatedData?.map((row, rowIndex) => (
                        <tr
                          key={rowIndex}
                          className="border-b border-surface-100 hover:bg-surface-50"
                        >
                          {data.columns?.map((col, colIndex) => (
                            <td
                              key={colIndex}
                              className="px-3 py-2.5 text-xs text-surface-600"
                            >
                              {row[col] ?? '-'}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {totalPages > 1 && (
                  <div className="flex items-center justify-between pt-3 border-t border-surface-200">
                    <p className="text-xs text-surface-400">
                      Page {currentPage + 1} of {totalPages}
                    </p>
                    <div className="flex gap-1">
                      <button
                        onClick={() => setCurrentPage((p) => Math.max(0, p - 1))}
                        disabled={currentPage === 0}
                        className="p-1.5 text-surface-400 hover:text-surface-700 disabled:opacity-40 disabled:cursor-not-allowed rounded-md hover:bg-surface-100"
                      >
                        <ChevronLeft className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() =>
                          setCurrentPage((p) => Math.min(totalPages - 1, p + 1))
                        }
                        disabled={currentPage === totalPages - 1}
                        className="p-1.5 text-surface-400 hover:text-surface-700 disabled:opacity-40 disabled:cursor-not-allowed rounded-md hover:bg-surface-100"
                      >
                        <ChevronRight className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                <div className="text-xs text-surface-400">
                  {data?.chunk_count} text chunks
                </div>
                <div className="prose max-w-none">
                  <pre className="whitespace-pre-wrap text-xs text-surface-600 bg-surface-50 p-4 rounded-lg border border-surface-200">
                    {data?.preview}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
