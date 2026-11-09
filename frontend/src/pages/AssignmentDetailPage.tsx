import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { assignmentService } from '../services/assignmentService';
import {
  workflowService,
  GeneratedFileItem,
  ReviewResultItem,
  ApprovalItem,
  SubmissionItem,
} from '../services/workflowService';
import { AssignmentDetail, AssignmentFile } from '../types';
import { StatusBadge } from '../components/common/StatusBadge';
import {
  ArrowLeft,
  Calendar,
  FileText,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Download,
  Lock,
  Sparkles,
  RefreshCw,
  Code2,
  Calculator,
  BookOpen,
  Send,
  HelpCircle,
  FileCode,
  FileSpreadsheet,
  Package,
  Terminal,
  Clock,
  Award,
  Check,
  ExternalLink,
  Upload,
} from 'lucide-react';

export const AssignmentDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [assignment, setAssignment] = useState<AssignmentDetail | null>(null);
  const [generatedFiles, setGeneratedFiles] = useState<GeneratedFileItem[]>([]);
  const [reviews, setReviews] = useState<ReviewResultItem[]>([]);
  const [approval, setApproval] = useState<ApprovalItem | null>(null);
  const [submission, setSubmission] = useState<SubmissionItem | null>(null);
  const [selectedFileId, setSelectedFileId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [clarificationText, setClarificationText] = useState('');
  const [studentNotes, setStudentNotes] = useState('');
  const [bannerMessage, setBannerMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [uploadingBrief, setUploadingBrief] = useState(false);

  const handleUploadBrief = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!id || !e.target.files || e.target.files.length === 0) return;
    const file = e.target.files[0];
    setUploadingBrief(true);
    try {
      await assignmentService.uploadAttachment(id, file);
      await fetchAssignmentData();
      setBannerMessage({
        type: 'success',
        text: `Successfully uploaded and parsed brief attachment: ${file.name}`,
      });
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err?.response?.data?.detail || 'Failed to upload attachment file.',
      });
    } finally {
      setUploadingBrief(false);
      e.target.value = '';
    }
  };

  const fetchAssignmentData = async () => {
    if (!id) return;
    try {
      const data = await assignmentService.getAssignmentDetail(id);
      setAssignment(data);

      const files = await workflowService.getGeneratedFiles(id);
      setGeneratedFiles(files);
      if (files.length > 0 && !selectedFileId) {
        // Default to ZIP bundle or first file
        const zipFile = files.find((f) => f.file_type === 'zip');
        setSelectedFileId(zipFile ? zipFile.id : files[0].id);
      }

      const reviewData = await workflowService.getAssignmentReviews(id);
      setReviews(reviewData);

      const approvalData = await workflowService.getActiveApproval(id);
      setApproval(approvalData);
      if (approvalData && approvalData.student_notes) {
        setStudentNotes(approvalData.student_notes);
      }

      const submissionData = await workflowService.getLatestSubmission(id);
      setSubmission(submissionData);
    } catch (err: any) {
      console.error('Failed to load assignment detail:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAssignmentData();
  }, [id]);

  const handleAnalyze = async () => {
    if (!id) return;
    setActionLoading('analyze');
    setBannerMessage(null);
    try {
      const res = await workflowService.analyzeAssignment(id);
      await fetchAssignmentData();
      if (res.is_ambiguous) {
        setBannerMessage({
          type: 'error',
          text: 'Ambiguity detected in assignment brief. Student clarification is required before generation.',
        });
      } else {
        setBannerMessage({
          type: 'success',
          text: 'Assignment requirements and rubric successfully analyzed!',
        });
      }
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to analyze assignment requirements.',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleClarify = async () => {
    if (!id || !clarificationText.trim()) return;
    setActionLoading('clarify');
    setBannerMessage(null);
    try {
      await workflowService.clarifyAssignment(id, clarificationText.trim());
      setClarificationText('');
      await fetchAssignmentData();
      setBannerMessage({
        type: 'success',
        text: 'Clarification submitted. Assignment updated and ready for generation.',
      });
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to submit clarification.',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleGenerate = async () => {
    if (!id) return;
    setActionLoading('generate');
    setBannerMessage(null);
    try {
      const res = await workflowService.generateAssignment(id);
      await fetchAssignmentData();
      if (res.status === 'NEEDS_STUDENT_INPUT') {
        setBannerMessage({
          type: 'error',
          text: 'Cannot generate solution: student clarification is required first.',
        });
      } else {
        setBannerMessage({
          type: 'success',
          text: `Autonomous solution generated successfully! Created ${res.files_count || 'deliverable'} files. Ready for QA verification.`,
        });
      }
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Autonomous generation pipeline encountered an error.',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleVerify = async () => {
    if (!id) return;
    setActionLoading('verify');
    setBannerMessage(null);
    try {
      const res = await workflowService.verifyAssignment(id);
      await fetchAssignmentData();
      if (res.is_passed) {
        setBannerMessage({
          type: 'success',
          text: `QA Verification Passed! Score: ${res.quality_score.toFixed(1)}%. Ready for student sign-off.`,
        });
      } else {
        setBannerMessage({
          type: 'error',
          text: `QA Verification Score: ${res.quality_score.toFixed(1)}%. Flaws detected during verification cycles.`,
        });
      }
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Verification pipeline encountered an error.',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleGrantApproval = async () => {
    if (!id) return;
    const fileIdToApprove = selectedFileId || (generatedFiles.length > 0 ? generatedFiles[0].id : null);
    if (!fileIdToApprove) {
      setBannerMessage({ type: 'error', text: 'Please select a deliverable file to approve.' });
      return;
    }

    setActionLoading('approve');
    setBannerMessage(null);
    try {
      const approved = await workflowService.grantApproval(id, fileIdToApprove, studentNotes.trim());
      await fetchAssignmentData();
      setBannerMessage({
        type: 'success',
        text: `Explicit approval granted and sealed with SHA-256: ${approved.file_sha256_checksum.slice(0, 16)}...`,
      });
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to grant approval.',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleSubmitToLMS = async () => {
    if (!id) return;
    setActionLoading('submit');
    setBannerMessage(null);
    try {
      const sub = await workflowService.submitAssignment(id);
      await fetchAssignmentData();
      setBannerMessage({
        type: 'success',
        text: `Successfully submitted to LMS! Confirmed with receipt ID: ${sub.lms_submission_id}`,
      });
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'LMS submission failed.',
      });
    } finally {
      setActionLoading(null);
    }
  };

  const handleDownload = async (fileId: string, filename: string) => {
    if (!id) return;
    try {
      await workflowService.downloadFile(id, fileId, filename);
    } catch (err: any) {
      setBannerMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to download deliverable.',
      });
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <RefreshCw className="w-8 h-8 text-brand-600 animate-spin" />
      </div>
    );
  }

  if (!assignment) {
    return (
      <div className="text-center py-12">
        <h2 className="text-lg font-semibold text-slate-900">Assignment Not Found</h2>
        <Link to="/assignments" className="text-brand-600 text-sm mt-2 inline-block">
          &larr; Back to assignments
        </Link>
      </div>
    );
  }

  const taskSpec = assignment.task_specification;
  const latestReview = reviews.length > 0 ? reviews[0] : null;
  const isApproved = Boolean(approval && approval.is_active);
  const isSubmitted = assignment.status === 'SUBMITTED' || Boolean(submission);

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      {/* Back button */}
      <Link
        to="/assignments"
        className="inline-flex items-center text-xs font-medium text-slate-500 hover:text-slate-900"
      >
        <ArrowLeft className="w-3.5 h-3.5 mr-1" />
        Back to assignments list
      </Link>

      {/* Banner message */}
      {bannerMessage && (
        <div
          className={`p-4 rounded-xl text-xs font-medium flex items-center justify-between ${
            bannerMessage.type === 'success'
              ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
              : 'bg-amber-50 text-amber-800 border border-amber-200'
          }`}
        >
          <div className="flex items-center space-x-2">
            {bannerMessage.type === 'success' ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            ) : (
              <AlertCircle className="w-4 h-4 text-amber-600" />
            )}
            <span>{bannerMessage.text}</span>
          </div>
          <button
            onClick={() => setBannerMessage(null)}
            className="text-slate-400 hover:text-slate-600 text-xs font-bold"
          >
            ×
          </button>
        </div>
      )}

      {/* Header with Actions */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center space-x-2">
              <span className="text-xs font-semibold text-brand-700 bg-brand-50 px-2 py-0.5 rounded">
                {assignment.course_code || 'COURSE'}
              </span>
              <span className="text-xs text-slate-500 font-medium">{assignment.course_name}</span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900">{assignment.title}</h1>
            {assignment.deadline && (
              <div className="flex items-center text-xs text-slate-500 pt-1">
                <Calendar className="w-3.5 h-3.5 mr-1 text-slate-400" />
                Due: {new Date(assignment.deadline).toLocaleString()}
              </div>
            )}
          </div>
          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3">
            <StatusBadge status={assignment.status} />

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleAnalyze}
                disabled={actionLoading !== null || isSubmitted}
                className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 disabled:opacity-50"
              >
                {actionLoading === 'analyze' ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <HelpCircle className="w-3.5 h-3.5 text-slate-500" />
                )}
                <span>Analyze</span>
              </button>

              <button
                type="button"
                onClick={handleGenerate}
                disabled={actionLoading !== null || assignment.status === 'NEEDS_STUDENT_INPUT' || isSubmitted}
                className="px-3 py-1.5 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 shadow-sm disabled:opacity-50"
              >
                {actionLoading === 'generate' ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Sparkles className="w-3.5 h-3.5 text-brand-200" />
                )}
                <span>Generate Draft</span>
              </button>

              <button
                type="button"
                onClick={handleVerify}
                disabled={actionLoading !== null || generatedFiles.length === 0 || isSubmitted}
                className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 shadow-sm disabled:opacity-50"
              >
                {actionLoading === 'verify' ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-200" />
                )}
                <span>Run QA Verification</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Ambiguity / Clarification Alert Form */}
      {(assignment.status === 'NEEDS_STUDENT_INPUT' || assignment.needs_clarification_prompt) && (
        <div className="bg-amber-50 border-2 border-amber-300 rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-start space-x-3">
            <div className="p-2 bg-amber-100 rounded-xl text-amber-800">
              <AlertCircle className="w-5 h-5 text-amber-700" />
            </div>
            <div className="space-y-1 flex-1">
              <h3 className="text-sm font-bold text-amber-900">
                Academic Clarification Needed Before Generation
              </h3>
              <p className="text-xs text-amber-800 leading-relaxed">
                The assignment analysis agent detected missing parameters, ambiguous instructions, or contradictory guidelines in the brief. UniMate AI will never invent assumptions without student guidance.
              </p>
              {assignment.needs_clarification_prompt && (
                <div className="mt-2 p-3 bg-white/80 rounded-xl border border-amber-200 text-xs font-medium text-amber-950">
                  <span className="font-bold text-amber-900 block mb-1">Analyst Query:</span>
                  {assignment.needs_clarification_prompt}
                </div>
              )}
            </div>
          </div>

          <div className="space-y-2 pt-2 border-t border-amber-200">
            <label className="block text-xs font-semibold text-amber-900">
              Your Clarification / Course Specifics:
            </label>
            <textarea
              rows={3}
              value={clarificationText}
              onChange={(e) => setClarificationText(e.target.value)}
              placeholder="e.g. The professor mentioned in lecture to assume frictionless boundary conditions and use Python 3.12."
              className="w-full p-3 bg-white border border-amber-300 rounded-xl text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-amber-500"
            />
            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleClarify}
                disabled={actionLoading === 'clarify' || !clarificationText.trim()}
                className="px-4 py-2 bg-amber-700 hover:bg-amber-800 text-white rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 shadow-sm disabled:opacity-50"
              >
                {actionLoading === 'clarify' ? (
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Send className="w-3.5 h-3.5" />
                )}
                <span>Submit Clarification & Resume</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Task Specification Card */}
      {taskSpec && (
        <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center space-x-2">
              {taskSpec.category === 'programming' ? (
                <Code2 className="w-5 h-5 text-indigo-600" />
              ) : taskSpec.category === 'math_engineering' ? (
                <Calculator className="w-5 h-5 text-emerald-600" />
              ) : (
                <BookOpen className="w-5 h-5 text-brand-600" />
              )}
              <h2 className="text-base font-semibold text-slate-900">Extracted Task Specification</h2>
            </div>
            <div className="flex items-center space-x-2">
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-800">
                {taskSpec.category?.toUpperCase() || 'GENERAL'}
              </span>
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-800">
                {taskSpec.primary_discipline || 'University Course'}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3 bg-slate-50 rounded-xl">
              <span className="text-slate-400 block mb-0.5">Referencing Style</span>
              <span className="font-semibold text-slate-800">{taskSpec.referencing_style || 'IEEE'}</span>
            </div>
            <div className="p-3 bg-slate-50 rounded-xl">
              <span className="text-slate-400 block mb-0.5">Target Length</span>
              <span className="font-semibold text-slate-800">
                {taskSpec.word_count_target ? `~${taskSpec.word_count_target} words` : 'Code Deliverable'}
              </span>
            </div>
            <div className="p-3 bg-slate-50 rounded-xl">
              <span className="text-slate-400 block mb-0.5">Languages / Tools</span>
              <span className="font-semibold text-slate-800">
                {taskSpec.required_languages?.length ? taskSpec.required_languages.join(', ') : 'Standard'}
              </span>
            </div>
            <div className="p-3 bg-slate-50 rounded-xl">
              <span className="text-slate-400 block mb-0.5">Confidence Score</span>
              <span className="font-semibold text-emerald-700">
                {taskSpec.confidence_score ? `${Math.round(taskSpec.confidence_score * 100)}%` : '95%'}
              </span>
            </div>
          </div>

          {/* Rubric Criteria */}
          {taskSpec.rubric && taskSpec.rubric.length > 0 && (
            <div className="space-y-2 pt-2">
              <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Marking Rubric Breakdown
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {taskSpec.rubric.map((crit: any, idx: number) => (
                  <div key={idx} className="p-3 bg-slate-50 rounded-xl text-xs space-y-1">
                    <div className="flex items-center justify-between font-semibold text-slate-800">
                      <span>{crit.criterion_name}</span>
                      <span className="text-brand-600 bg-brand-50 px-2 py-0.5 rounded text-[11px]">
                        {crit.max_points} pts
                      </span>
                    </div>
                    <p className="text-slate-500 text-[11px] leading-relaxed">{crit.description}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Independent QA Verification Report Card (Phase 5) */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="flex items-center space-x-2">
            <ShieldCheck className="w-5 h-5 text-emerald-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Independent Quality Assurance (QA) Verification
            </h2>
          </div>
          {latestReview && (
            <div className="flex items-center space-x-2">
              <span className="text-xs font-medium text-slate-500">
                Cycle {latestReview.iteration} of 3
              </span>
              <span
                className={`text-xs font-bold px-3 py-1 rounded-full border ${
                  latestReview.is_passed
                    ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                    : 'bg-amber-50 text-amber-800 border-amber-200'
                }`}
              >
                Score: {latestReview.quality_score.toFixed(1)}% ({latestReview.is_passed ? 'PASSED' : 'REVISIONS NEEDED'})
              </span>
            </div>
          )}
        </div>

        {!latestReview ? (
          <div className="text-center py-8 text-xs text-slate-500 space-y-2">
            <ShieldCheck className="w-8 h-8 text-slate-300 mx-auto" />
            <p>
              No independent QA verification has been run yet. Once solution drafts are generated, click <strong>Run QA Verification</strong> above to evaluate rubric compliance and sandbox execution.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Reviewer Agent Comments */}
            {latestReview.reviewer_agent_comments && (
              <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-200 text-xs text-slate-700 leading-relaxed">
                <span className="font-bold text-slate-900 block mb-1">Reviewer Evaluation Summary:</span>
                {latestReview.reviewer_agent_comments}
              </div>
            )}

            {/* Deterministic Sandbox Runner Output */}
            {latestReview.code_test_results && (
              <div className="p-4 bg-slate-900 text-slate-100 rounded-xl space-y-2 text-xs font-mono">
                <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                  <div className="flex items-center space-x-2">
                    <Terminal className="w-4 h-4 text-emerald-400" />
                    <span className="font-semibold text-slate-200">Sandbox Test Execution Runner</span>
                  </div>
                  <div className="flex items-center space-x-3 text-[11px]">
                    <span className="flex items-center text-slate-400">
                      <Clock className="w-3 h-3 mr-1" />
                      {latestReview.code_test_results.execution_time_ms} ms
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded font-bold ${
                        latestReview.code_test_results.success
                          ? 'bg-emerald-900/60 text-emerald-400'
                          : 'bg-rose-900/60 text-rose-400'
                      }`}
                    >
                      Exit Code {latestReview.code_test_results.exit_code}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2 pt-1 text-[11px]">
                  <div>Tests Run: <span className="font-bold text-white">{latestReview.code_test_results.tests_run}</span></div>
                  <div>Passed: <span className="font-bold text-emerald-400">{latestReview.code_test_results.tests_passed}</span></div>
                  <div>Failed: <span className="font-bold text-rose-400">{latestReview.code_test_results.tests_failed}</span></div>
                </div>

                {latestReview.code_test_results.errors_detected?.length > 0 && (
                  <div className="mt-2 p-2 bg-rose-950/60 border border-rose-800 rounded text-[11px] text-rose-300">
                    <span className="font-bold block mb-1">Detected Runtime Errors:</span>
                    {latestReview.code_test_results.errors_detected.map((err, i) => (
                      <div key={i} className="truncate">• {err}</div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Rubric Evaluation Breakdown */}
            {latestReview.rubric_evaluation?.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-slate-600 uppercase tracking-wider flex items-center">
                  <Award className="w-3.5 h-3.5 mr-1 text-slate-400" />
                  Rubric Compliance Evaluation
                </h4>
                <div className="space-y-2">
                  {latestReview.rubric_evaluation.map((crit, idx) => (
                    <div key={idx} className="p-3 bg-slate-50 rounded-xl border border-slate-200 text-xs space-y-1">
                      <div className="flex items-center justify-between font-semibold text-slate-800">
                        <span>{crit.criterion_name}</span>
                        <span className="text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded text-[11px] border border-emerald-100 font-mono">
                          {crit.awarded_points} / {crit.max_points} pts
                        </span>
                      </div>
                      <p className="text-slate-500 text-[11px] leading-relaxed">{crit.evaluation_notes}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Detected Flaws / Gaps */}
            {latestReview.detected_flaws && latestReview.detected_flaws.length > 0 && (
              <div className="space-y-2 pt-2 border-t border-slate-100">
                <h4 className="text-xs font-semibold text-slate-600 uppercase tracking-wider flex items-center">
                  <AlertCircle className="w-3.5 h-3.5 mr-1 text-amber-500" />
                  Detected Flaws & Corrective Actions
                </h4>
                <div className="space-y-2">
                  {latestReview.detected_flaws.map((flaw, idx) => (
                    <div
                      key={idx}
                      className={`p-3 rounded-xl border text-xs space-y-1 ${
                        flaw.severity === 'critical'
                          ? 'bg-rose-50 border-rose-200 text-rose-900'
                          : flaw.severity === 'warning'
                          ? 'bg-amber-50 border-amber-200 text-amber-900'
                          : 'bg-slate-50 border-slate-200 text-slate-800'
                      }`}
                    >
                      <div className="flex items-center justify-between font-bold">
                        <span className="capitalize">{flaw.category} Flaw: {flaw.description}</span>
                        <span className="text-[10px] uppercase font-mono px-1.5 py-0.5 rounded bg-white/70">
                          {flaw.severity}
                        </span>
                      </div>
                      <p className="text-[11px] opacity-90">
                        <strong>Suggested Fix:</strong> {flaw.suggested_fix}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Generated Deliverables Section */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center space-x-2">
            <Package className="w-5 h-5 text-brand-600" />
            <h2 className="text-base font-semibold text-slate-900">Generated Solution Deliverables</h2>
          </div>
          <span className="text-xs text-slate-500 font-medium">
            {generatedFiles.length} file{generatedFiles.length === 1 ? '' : 's'} ready
          </span>
        </div>

        {generatedFiles.length === 0 ? (
          <div className="text-center py-8 text-xs text-slate-500">
            No solution deliverables generated yet. Click <strong>Generate Draft</strong> above to start autonomous generation.
          </div>
        ) : (
          <div className="space-y-3">
            {generatedFiles.map((file) => (
              <div
                key={file.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between p-3.5 bg-slate-50 hover:bg-slate-100/80 rounded-xl border border-slate-200 transition gap-3"
              >
                <div className="flex items-center space-x-3">
                  <div className="p-2 bg-white rounded-lg border border-slate-200">
                    {file.file_type === 'pdf' ? (
                      <FileText className="w-4 h-4 text-rose-500" />
                    ) : file.file_type === 'docx' ? (
                      <FileSpreadsheet className="w-4 h-4 text-blue-500" />
                    ) : file.file_type === 'zip' ? (
                      <Package className="w-4 h-4 text-amber-500" />
                    ) : (
                      <FileCode className="w-4 h-4 text-emerald-500" />
                    )}
                  </div>
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="text-xs font-semibold text-slate-900">{file.filename}</span>
                      <span className="text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-brand-50 text-brand-700">
                        v{file.version_number}
                      </span>
                    </div>
                    {file.content_summary && (
                      <p className="text-[11px] text-slate-500 mt-0.5">{file.content_summary}</p>
                    )}
                    <div className="text-[10px] font-mono text-slate-400 mt-1">
                      SHA-256: {file.sha256_checksum}
                    </div>
                  </div>
                </div>

                <div className="flex items-center space-x-2">
                  <button
                    onClick={() => handleDownload(file.id, file.filename)}
                    className="inline-flex items-center px-3 py-1.5 bg-white hover:bg-slate-100 text-slate-700 border border-slate-200 rounded-lg text-xs font-medium transition shadow-sm space-x-1 cursor-pointer"
                  >
                    <Download className="w-3.5 h-3.5 text-slate-500" />
                    <span>Download</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Instructions and Attachments */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white border border-slate-200 rounded-2xl p-6 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900 mb-3 flex items-center">
              <FileText className="w-4 h-4 mr-2 text-brand-600" />
              Original Assignment Instructions
            </h2>
            <div className="text-sm text-slate-600 leading-relaxed whitespace-pre-wrap">
              {assignment.description_text || 'No textual description provided by LMS.'}
            </div>

            {(!assignment.description_text || assignment.description_text.trim() === '') && (!assignment.files || assignment.files.length === 0) && (
              <div className="p-3.5 bg-amber-50 border border-amber-200 rounded-xl text-xs text-amber-900 space-y-1 my-3">
                <span className="font-bold flex items-center">
                  <AlertCircle className="w-3.5 h-3.5 mr-1 text-amber-700" />
                  No problem set or lab sheet attached in LMS
                </span>
                <p className="text-amber-800">
                  This Moodle submission item has no description or file attached. Upload your Lab Sheet PDF below or provide problem specifications under &quot;Academic Clarification Needed&quot; to generate a complete solution.
                </p>
              </div>
            )}

            <div className="mt-4 pt-4 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h4 className="text-xs font-semibold text-slate-800">Supplementary Brief & Lab Sheet</h4>
                <p className="text-[11px] text-slate-500">Attach course guidelines, problem sets, or PDF lab handouts</p>
              </div>
              <label className="inline-flex items-center px-3.5 py-2 bg-brand-50 hover:bg-brand-100 text-brand-700 border border-brand-200 rounded-xl text-xs font-semibold cursor-pointer transition space-x-1.5 shrink-0">
                <Upload className={`w-3.5 h-3.5 ${uploadingBrief ? 'animate-bounce' : ''}`} />
                <span>{uploadingBrief ? 'Uploading...' : 'Upload Lab Sheet / Brief'}</span>
                <input
                  type="file"
                  className="hidden"
                  onChange={handleUploadBrief}
                  disabled={uploadingBrief || isSubmitted}
                  accept=".pdf,.docx,.doc,.txt,.py,.java,.cpp,.zip"
                />
              </label>
            </div>

            {assignment.files && assignment.files.length > 0 && (
              <div className="mt-4 pt-4 border-t border-slate-100">
                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                  LMS & Uploaded Attachments ({assignment.files.length})
                </h4>
                <div className="space-y-2">
                  {assignment.files.map((file: AssignmentFile) => (
                    <div
                      key={file.id}
                      className="flex items-center justify-between p-3 bg-slate-50 rounded-xl text-xs text-slate-700"
                    >
                      <div className="flex items-center space-x-2">
                        <FileText className="w-4 h-4 text-slate-400" />
                        <span className="font-medium">{file.filename}</span>
                        <span className="text-slate-400">({Math.round(file.file_size_bytes / 1024)} KB)</span>
                      </div>
                      <span className="text-[10px] font-mono text-slate-400">SHA: {file.sha256_checksum.slice(0, 8)}...</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Student Sign-off and LMS Submission Lock (Phase 6) */}
        <div className="space-y-6">
          <div className="bg-gradient-to-br from-white to-brand-50/30 border-2 border-brand-200 rounded-2xl p-6 shadow-sm space-y-4">
            <div className="flex items-center space-x-2 border-b border-brand-100 pb-3">
              <Lock className="w-5 h-5 text-brand-600" />
              <h3 className="text-base font-bold text-slate-900">Student Sign-Off & Submission</h3>
            </div>

            {/* Submission Receipt (if already submitted) */}
            {isSubmitted && submission && (
              <div className="p-4 bg-emerald-50 rounded-xl border border-emerald-200 text-xs text-emerald-900 space-y-2">
                <div className="flex items-center space-x-2 font-bold text-emerald-800">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                  <span>LMS Submission Confirmed & Verified</span>
                </div>
                <div className="text-[11px] text-slate-600 space-y-1">
                  <div>LMS Receipt ID: <span className="font-mono font-bold text-slate-800">{submission.lms_submission_id}</span></div>
                  <div>Verified At: <span className="font-medium">{submission.verified_at ? new Date(submission.verified_at).toLocaleString() : 'Just now'}</span></div>
                  <div>SHA-256 Receipt: <span className="font-mono text-[10px] text-slate-500 block truncate">{approval?.file_sha256_checksum}</span></div>
                </div>
              </div>
            )}

            {/* Active Cryptographic Approval Lock (if approved) */}
            {isApproved && approval && !isSubmitted && (
              <div className="p-3.5 bg-emerald-50/80 rounded-xl border border-emerald-200 text-xs text-emerald-900 space-y-2">
                <div className="flex items-center space-x-1.5 font-bold text-emerald-800">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  <span>Cryptographically Signed & Locked</span>
                </div>
                <p className="text-[11px] text-slate-600">
                  Signed at: {new Date(approval.approved_at).toLocaleString()}
                </p>
                <div className="text-[10px] font-mono text-slate-500 truncate">
                  SHA-256 Seal: {approval.file_sha256_checksum}
                </div>
              </div>
            )}

            {!isSubmitted && (
              <>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Academic integrity requirement: The system will <strong>never submit without your explicit sign-off</strong>. Review generated deliverables and enter notes before granting submission authorization.
                </p>

                {/* Deliverable Selector for Approval */}
                {generatedFiles.length > 0 && !isApproved && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Deliverable File to Sign & Submit:
                    </label>
                    <select
                      value={selectedFileId}
                      onChange={(e) => setSelectedFileId(e.target.value)}
                      className="w-full p-2 bg-white border border-slate-200 rounded-xl text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
                    >
                      {generatedFiles.map((f) => (
                        <option key={f.id} value={f.id}>
                          {f.filename} (v{f.version_number})
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Student Verification Notes (Optional)
                  </label>
                  <textarea
                    rows={3}
                    value={studentNotes}
                    onChange={(e) => setStudentNotes(e.target.value)}
                    disabled={isApproved}
                    placeholder="e.g. Reviewed code logic, unit tests, and QA verification scores."
                    className="w-full p-2.5 bg-white border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-brand-500 disabled:bg-slate-50 disabled:text-slate-500"
                  />
                </div>

                <div className="p-3 bg-amber-50 rounded-xl border border-amber-200 text-[11px] text-amber-800 space-y-1">
                  <div className="font-semibold flex items-center">
                    <AlertCircle className="w-3.5 h-3.5 mr-1 text-amber-600" />
                    Cryptographic Integrity Seal
                  </div>
                  <div>Approval binds strictly to the SHA-256 hash of the generated deliverable. Any file change immediately invalidates sign-off.</div>
                </div>

                {!isApproved ? (
                  <button
                    type="button"
                    onClick={handleGrantApproval}
                    disabled={
                      actionLoading !== null ||
                      generatedFiles.length === 0 ||
                      (assignment.status !== 'READY_FOR_APPROVAL' && assignment.status !== 'TESTING')
                    }
                    className="w-full py-2.5 px-4 bg-brand-600 hover:bg-brand-700 text-white rounded-xl text-xs font-semibold transition shadow-sm flex items-center justify-center space-x-2 disabled:opacity-50"
                  >
                    {actionLoading === 'approve' ? (
                      <RefreshCw className="w-4 h-4 animate-spin" />
                    ) : (
                      <ShieldCheck className="w-4 h-4" />
                    )}
                    <span>
                      {assignment.status !== 'READY_FOR_APPROVAL' && assignment.status !== 'TESTING'
                        ? 'Requires QA Verification First'
                        : 'Grant Explicit Cryptographic Approval'}
                    </span>
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={handleSubmitToLMS}
                    disabled={actionLoading !== null}
                    className="w-full py-2.5 px-4 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-semibold transition shadow-sm flex items-center justify-center space-x-2 disabled:opacity-50"
                  >
                    {actionLoading === 'submit' ? (
                      <RefreshCw className="w-4 h-4 animate-spin" />
                    ) : (
                      <Send className="w-4 h-4" />
                    )}
                    <span>Submit Approved Deliverable to LMS</span>
                  </button>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
