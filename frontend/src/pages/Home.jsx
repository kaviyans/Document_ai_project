import { useState } from 'react';
import { FileUp, MessageSquare, ChevronRight } from 'lucide-react';
import { motion } from 'framer-motion';
import UploadBox from '../components/UploadBox';
import ChatWindow from '../components/ChatWindow';
import DocumentList from '../components/DocumentList';
import useDocuments from '../hooks/useDocuments';

export default function Home() {
  const [activeTab, setActiveTab] = useState('chat');
  const { documents, isLoading, refetch } = useDocuments();

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <div className="grid lg:grid-cols-2 gap-6">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="space-y-5"
        >
          <div className="bg-white rounded-lg border border-surface-200 shadow-sm p-5">
            <div className="flex items-center gap-2 mb-3">
              <FileUp className="w-4 h-4 text-primary-600" />
              <h2 className="text-sm font-semibold text-surface-800">Upload Documents</h2>
            </div>
            <UploadBox onUploadComplete={refetch} />
          </div>

          <div className="bg-white rounded-lg border border-surface-200 shadow-sm p-5">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-semibold text-surface-800">
                Your Documents ({documents.length})
              </h2>
            </div>
            <DocumentList
              documents={documents}
              isLoading={isLoading}
              onRefresh={refetch}
            />
          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1, duration: 0.3 }}
          className="h-[calc(100vh-10rem)] min-h-[600px]"
        >
          <ChatWindow />
        </motion.div>
      </div>
    </div>
  );
}
