import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  FileText,
  Database,
  Activity,
  HardDrive,
  Server,
  RefreshCw,
  CheckCircle,
  XCircle,
  AlertTriangle,
} from 'lucide-react';
import { motion } from 'framer-motion';
import clsx from 'clsx';
import healthService from '../services/healthService';
import useDocuments from '../hooks/useDocuments';

export default function Dashboard() {
  const { documents } = useDocuments();
  
  const { data: health, isLoading: healthLoading, refetch: refetchHealth } = useQuery({
    queryKey: ['health'],
    queryFn: healthService.check,
    refetchInterval: 30000,
  });

  const stats = [
    {
      name: 'Total Documents',
      value: documents.length,
      icon: FileText,
      color: 'text-blue-600',
      bgColor: 'bg-blue-50',
    },
    {
      name: 'Text Documents',
      value: documents.filter((d) => !d.is_structured).length,
      icon: FileText,
      color: 'text-purple-600',
      bgColor: 'bg-purple-50',
    },
    {
      name: 'Data Files',
      value: documents.filter((d) => d.is_structured).length,
      icon: Database,
      color: 'text-green-600',
      bgColor: 'bg-green-50',
    },
    {
      name: 'Processing',
      value: documents.filter((d) => d.status === 'processing').length,
      icon: Activity,
      color: 'text-amber-600',
      bgColor: 'bg-amber-50',
    },
  ];

  const getStatusIcon = (status) => {
    if (status?.includes('connected') || status?.includes('ready') || status?.includes('available')) {
      return { icon: CheckCircle, color: 'text-green-600' };
    }
    if (status?.includes('error')) {
      return { icon: XCircle, color: 'text-red-500' };
    }
    return { icon: AlertTriangle, color: 'text-amber-500' };
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
      >
        <h1 className="text-xl font-semibold text-surface-800 mb-6">Dashboard</h1>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
          {stats.map((stat, index) => (
            <motion.div
              key={stat.name}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.05 }}
              className="bg-white rounded-lg border border-surface-200 shadow-sm p-5"
            >
              <div className="flex items-center gap-3">
                <div className={clsx('p-2.5 rounded-lg', stat.bgColor)}>
                  <stat.icon className={clsx('w-5 h-5', stat.color)} />
                </div>
                <div>
                  <p className="text-xl font-bold text-surface-800">{stat.value}</p>
                  <p className="text-xs text-surface-500">{stat.name}</p>
                </div>
              </div>
            </motion.div>
          ))}
        </div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
          className="bg-white rounded-lg border border-surface-200 shadow-sm p-5"
        >
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Server className="w-4 h-4 text-primary-600" />
              <h2 className="text-sm font-semibold text-surface-800">System Status</h2>
            </div>
            <button
              onClick={() => refetchHealth()}
              className="p-1.5 text-surface-400 hover:text-surface-600 hover:bg-surface-100 rounded-md transition-colors"
            >
              <RefreshCw className={clsx('w-3.5 h-3.5', healthLoading && 'animate-spin')} />
            </button>
          </div>

          {health ? (
            <div className="space-y-3">
              <div className="flex items-center gap-2.5 p-3 bg-surface-50 rounded-md border border-surface-200">
                <div
                  className={clsx(
                    'w-2.5 h-2.5 rounded-full',
                    health.status === 'healthy' ? 'bg-green-500' : 'bg-amber-500'
                  )}
                />
                <span className="text-sm font-medium text-surface-800 capitalize">{health.status}</span>
                <span className="text-xs text-surface-400">
                  v{health.version} &middot; {health.environment}
                </span>
              </div>

              <div className="grid sm:grid-cols-3 gap-3">
                {health.services &&
                  Object.entries(health.services).map(([service, status]) => {
                    const statusInfo = getStatusIcon(status);
                    return (
                      <div
                        key={service}
                        className="flex items-center gap-2.5 p-3 bg-surface-50 rounded-md border border-surface-200"
                      >
                        <statusInfo.icon className={clsx('w-4 h-4', statusInfo.color)} />
                        <div>
                          <p className="text-sm font-medium text-surface-800 capitalize">{service}</p>
                          <p className="text-[11px] text-surface-400">{status}</p>
                        </div>
                      </div>
                    );
                  })}
              </div>
            </div>
          ) : (
            <div className="text-center py-8 text-surface-400 text-sm">
              {healthLoading ? 'Loading...' : 'Unable to fetch system status'}
            </div>
          )}
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="mt-6 bg-white rounded-lg border border-surface-200 shadow-sm p-5"
        >
          <h2 className="text-sm font-semibold text-surface-800 mb-4">Document Types</h2>
          <div className="space-y-3">
            {['pdf', 'docx', 'txt', 'csv', 'xlsx'].map((type) => {
              const count = documents.filter((d) => d.file_type === type).length;
              const percentage = documents.length > 0 ? (count / documents.length) * 100 : 0;
              return (
                <div key={type} className="space-y-1.5">
                  <div className="flex justify-between text-xs">
                    <span className="text-surface-600 uppercase font-medium">{type}</span>
                    <span className="text-surface-400">{count} files</span>
                  </div>
                  <div className="h-1.5 bg-surface-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary-500 rounded-full transition-all duration-500"
                      style={{ width: `${percentage}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </motion.div>
      </motion.div>
    </div>
  );
}
