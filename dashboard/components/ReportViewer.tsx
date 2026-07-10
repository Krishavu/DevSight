"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import FindingCard from "./FindingCard";

interface ReportViewerProps {
  reportId: string;
  onReset: () => void;
}

export default function ReportViewer({ reportId, onReset }: ReportViewerProps) {
  const [reportData, setReportData] = useState<any | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"security" | "complexity" | "recs">("security");

  useEffect(() => {
    const fetchReport = async () => {
      setIsLoading(true);
      setError(null);
      try {
        const response = await fetch(`/api/report/${reportId}`);
        if (!response.ok) {
          throw new Error(`Failed to load report: ${response.statusText}`);
        }
        const data = await response.json();
        setReportData(data);
      } catch (err: any) {
        setError(err.message || "Failed to load code review report.");
      } finally {
        setIsLoading(false);
      }
    };

    fetchReport();
  }, [reportId]);

  if (isLoading) {
    return (
      <div className="glass p-12 rounded-3xl shadow-2xl relative overflow-hidden max-w-2xl w-full text-center">
        <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-indigo-500/20 to-transparent" />
        <div className="flex flex-col items-center justify-center space-y-4">
          <div className="h-10 w-10 animate-spin rounded-full border-4 border-indigo-500 border-t-transparent" />
          <p className="text-zinc-400 text-sm">Retrieving structured review report...</p>
        </div>
      </div>
    );
  }

  if (error || !reportData) {
    return (
      <div className="glass p-8 rounded-3xl shadow-2xl relative overflow-hidden max-w-xl w-full text-center space-y-6">
        <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-indigo-500/20 to-transparent" />
        <div className="inline-flex p-3 rounded-full bg-red-500/10 border border-red-500/20 text-red-400 mb-2">
          <svg className="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
        </div>
        <h3 className="text-xl font-bold text-white">Error Loading Report</h3>
        <p className="text-zinc-400 text-sm leading-relaxed">
          {error || "Review report payload is missing or invalid."}
        </p>
        <button
          onClick={onReset}
          className="px-6 py-3 text-sm font-semibold rounded-xl bg-zinc-900 border border-zinc-800 text-white hover:bg-zinc-800 transition-all duration-200"
        >
          Go Back
        </button>
      </div>
    );
  }

  const { report, metadata } = reportData;
  const summary = report.summary;
  const score = summary.overall_score;

  // Determine score color styles
  const getScoreColor = (val: number) => {
    if (val >= 80) return "text-emerald-500 border-emerald-500/30";
    if (val >= 50) return "text-amber-500 border-amber-500/30";
    return "text-red-500 border-red-500/30";
  };

  const getScoreGlow = (val: number) => {
    if (val >= 80) return "shadow-emerald-500/5";
    if (val >= 50) return "shadow-amber-500/5";
    return "shadow-red-500/5";
  };

  const secFindings = report.security_findings || [];
  const compFindings = report.complexity_findings || [];
  const bugFindings = report.bug_patterns || [];
  const recs = report.recommendations || [];

  return (
    <div className="w-full max-w-4xl space-y-6 z-10 pb-12">
      {/* Back button */}
      <div className="flex justify-between items-center">
        <div className="flex items-center gap-3">
          <button
            onClick={onReset}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-semibold rounded-xl border border-zinc-800 bg-zinc-900 text-zinc-300 hover:bg-zinc-800 hover:text-white transition-all duration-200"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Audit Another PR
          </button>
          
          <Link
            href="/history"
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-semibold rounded-xl border border-zinc-800 bg-zinc-900 text-zinc-300 hover:bg-zinc-800 hover:text-white transition-all duration-200"
          >
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Review History
          </Link>
        </div>
        
        {metadata.pr_url && (
          <a
            href={metadata.pr_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-semibold rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 hover:bg-indigo-500/20 transition-all duration-200"
          >
            Open on GitHub
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
            </svg>
          </a>
        )}
      </div>

      {/* Main Grid: Score and Metadata */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Quality Score Circle */}
        <div className={`glass p-6 rounded-3xl shadow-xl flex flex-col items-center justify-center text-center ${getScoreGlow(score)}`}>
          <div className="relative flex items-center justify-center h-32 w-32">
            <svg className="w-full h-full transform -rotate-90">
              <circle
                cx="64"
                cy="64"
                r="56"
                className="text-zinc-900"
                strokeWidth="5"
                stroke="currentColor"
                fill="transparent"
              />
              <circle
                cx="64"
                cy="64"
                r="56"
                className={`transition-all duration-1000 ease-out`}
                strokeWidth="5"
                strokeDasharray={`${2 * Math.PI * 56}`}
                strokeDashoffset={`${2 * Math.PI * 56 * (1 - score / 100)}`}
                strokeLinecap="round"
                stroke="currentColor"
                fill="transparent"
              />
            </svg>
            <div className="absolute flex flex-col items-center justify-center">
              <span className={`text-3xl font-extrabold tracking-tight ${getScoreColor(score)}`}>{score}</span>
              <span className="text-[9px] uppercase tracking-wider font-bold text-zinc-500 mt-0.5">Quality Score</span>
            </div>
          </div>
          <div className="mt-4">
            <h3 className="text-sm font-semibold text-white">Overall Rating</h3>
            <p className="text-xs text-zinc-400 mt-0.5">
              {score >= 80 ? "Excellent Code Quality" : score >= 50 ? "Acceptable, needs refactoring" : "Low quality - Critical fixes required"}
            </p>
          </div>
        </div>

        {/* Audit Details */}
        <div className="glass p-6 rounded-3xl shadow-xl md:col-span-2 space-y-4">
          <h3 className="text-md font-bold text-white">Repository Audit Details</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1">
              <span className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block">Repository</span>
              <span className="text-sm font-semibold text-zinc-200">{metadata.repository}</span>
            </div>
            {metadata.branch && (
              <div className="space-y-1">
                <span className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block">Branch</span>
                <span className="text-sm font-semibold text-zinc-200">{metadata.branch}</span>
              </div>
            )}
            {metadata.commit_sha && (
              <div className="space-y-1">
                <span className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block">Commit SHA</span>
                <span className="text-xs font-mono text-zinc-400 break-all select-all">{metadata.commit_sha}</span>
              </div>
            )}
            <div className="space-y-1">
              <span className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block">Analysis Timestamp</span>
              <span className="text-xs text-zinc-400">{new Date(metadata.created_at).toLocaleString()}</span>
            </div>
          </div>

          {/* Finding Statistics */}
          <div className="border-t border-zinc-900 pt-4">
            <span className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block mb-2">Findings Summary</span>
            <div className="flex flex-wrap gap-2">
              <span className="text-xs font-semibold px-3 py-1.5 rounded-xl bg-red-500/10 text-red-400 border border-red-500/20">
                🚨 Critical: {summary.critical_count}
              </span>
              <span className="text-xs font-semibold px-3 py-1.5 rounded-xl bg-orange-500/10 text-orange-400 border border-orange-500/20">
                ⚠️ High: {summary.high_count}
              </span>
              <span className="text-xs font-semibold px-3 py-1.5 rounded-xl bg-yellow-500/10 text-yellow-400 border border-yellow-500/20">
                ⚡ Medium: {summary.medium_count}
              </span>
              <span className="text-xs font-semibold px-3 py-1.5 rounded-xl bg-sky-500/10 text-sky-400 border border-sky-500/20">
                ℹ️ Low: {summary.low_count}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Tabs Selector */}
      <div className="flex border-b border-zinc-900">
        <button
          onClick={() => setActiveTab("security")}
          className={`px-5 py-4 text-sm font-semibold tracking-wider uppercase border-b-2 transition-all duration-200 ${
            activeTab === "security"
              ? "border-indigo-500 text-indigo-400 bg-indigo-500/5"
              : "border-transparent text-zinc-500 hover:text-zinc-300"
          }`}
        >
          Security Vulnerabilities ({secFindings.length})
        </button>
        <button
          onClick={() => setActiveTab("complexity")}
          className={`px-5 py-4 text-sm font-semibold tracking-wider uppercase border-b-2 transition-all duration-200 ${
            activeTab === "complexity"
              ? "border-indigo-500 text-indigo-400 bg-indigo-500/5"
              : "border-transparent text-zinc-500 hover:text-zinc-300"
          }`}
        >
          Code Health Warnings ({compFindings.length})
        </button>
        <button
          onClick={() => setActiveTab("recs")}
          className={`px-5 py-4 text-sm font-semibold tracking-wider uppercase border-b-2 transition-all duration-200 ${
            activeTab === "recs"
              ? "border-indigo-500 text-indigo-400 bg-indigo-500/5"
              : "border-transparent text-zinc-500 hover:text-zinc-300"
          }`}
        >
          Action Recommendations ({recs.length})
        </button>
      </div>

      {/* Tab Panels */}
      <div className="space-y-4">
        {/* Security Tab */}
        {activeTab === "security" && (
          <div className="space-y-4">
            {secFindings.length === 0 ? (
              <div className="glass p-8 rounded-2xl text-center text-sm text-zinc-500 italic">
                No security vulnerabilities detected. Nice job!
              </div>
            ) : (
              secFindings.map((finding: any) => (
                <FindingCard key={finding.finding_id} finding={finding} type="security" />
              ))
            )}
          </div>
        )}

        {/* Complexity Tab */}
        {activeTab === "complexity" && (
          <div className="space-y-4">
            {compFindings.length === 0 ? (
              <div className="glass p-8 rounded-2xl text-center text-sm text-zinc-500 italic">
                All complexity indicators look great. No warnings.
              </div>
            ) : (
              compFindings.map((finding: any) => (
                <FindingCard key={finding.finding_id} finding={finding} type="complexity" />
              ))
            )}
          </div>
        )}

        {/* Recommendations Tab */}
        {activeTab === "recs" && (
          <div className="glass p-6 rounded-3xl shadow-xl space-y-4">
            <h3 className="text-md font-bold text-white">Prioritized Recommendation Action Items</h3>
            {recs.length === 0 ? (
              <div className="text-sm text-zinc-500 italic">
                No recommended modifications needed.
              </div>
            ) : (
              <div className="space-y-3 pt-2">
                {recs.map((rec: any) => (
                  <div key={rec.priority} className="flex gap-4 p-4 rounded-2xl bg-zinc-950 border border-zinc-900 items-start">
                    <span className="shrink-0 flex items-center justify-center h-6 w-6 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-xs font-bold">
                      {rec.priority}
                    </span>
                    <div className="space-y-1">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-zinc-500 block">
                        Category: {rec.category}
                      </span>
                      <p className="text-sm text-zinc-200">{rec.action}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
