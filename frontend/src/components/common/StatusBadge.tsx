import React from 'react';
import { AssignmentStatus } from '../../types';

interface StatusBadgeProps {
  status: AssignmentStatus;
}

const statusConfig: Record<AssignmentStatus, { label: string; bg: string; text: string; dot: string }> = {
  DETECTED: { label: 'Detected', bg: 'bg-slate-100', text: 'text-slate-700', dot: 'bg-slate-400' },
  DOWNLOADING: { label: 'Downloading', bg: 'bg-sky-50', text: 'text-sky-700', dot: 'bg-sky-400' },
  DOWNLOADED: { label: 'Downloaded', bg: 'bg-sky-100', text: 'text-sky-800', dot: 'bg-sky-500' },
  ANALYZING: { label: 'Analyzing', bg: 'bg-indigo-50', text: 'text-indigo-700', dot: 'bg-indigo-400 animate-pulse' },
  GENERATING: { label: 'Generating', bg: 'bg-purple-50', text: 'text-purple-700', dot: 'bg-purple-400 animate-pulse' },
  TESTING: { label: 'Testing Sandbox', bg: 'bg-amber-50', text: 'text-amber-700', dot: 'bg-amber-400 animate-pulse' },
  REVIEWING: { label: 'QA Verification', bg: 'bg-blue-50', text: 'text-blue-700', dot: 'bg-blue-400 animate-pulse' },
  CORRECTING: { label: 'Self-Correcting', bg: 'bg-orange-50', text: 'text-orange-700', dot: 'bg-orange-400 animate-pulse' },
  READY_FOR_APPROVAL: { label: 'Ready for Approval', bg: 'bg-emerald-100', text: 'text-emerald-800', dot: 'bg-emerald-500' },
  APPROVED: { label: 'Approved by Student', bg: 'bg-emerald-200', text: 'text-emerald-900', dot: 'bg-emerald-600' },
  SUBMITTING: { label: 'Submitting to LMS', bg: 'bg-teal-50', text: 'text-teal-700', dot: 'bg-teal-400 animate-pulse' },
  SUBMITTED: { label: 'Submitted to LMS', bg: 'bg-teal-100', text: 'text-teal-800', dot: 'bg-teal-500' },
  FAILED: { label: 'Failed', bg: 'bg-rose-100', text: 'text-rose-800', dot: 'bg-rose-500' },
  NEEDS_STUDENT_INPUT: { label: 'Needs Your Input', bg: 'bg-amber-100', text: 'text-amber-800', dot: 'bg-amber-500' },
  REJECTED: { label: 'Changes Requested', bg: 'bg-yellow-100', text: 'text-yellow-800', dot: 'bg-yellow-500' },
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status }) => {
  const config = statusConfig[status] || {
    label: status,
    bg: 'bg-gray-100',
    text: 'text-gray-700',
    dot: 'bg-gray-400',
  };

  return (
    <span
      className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${config.bg} ${config.text} border border-transparent shadow-sm`}
    >
      <span className={`w-1.5 h-1.5 rounded-full mr-1.5 ${config.dot}`}></span>
      {config.label}
    </span>
  );
};
