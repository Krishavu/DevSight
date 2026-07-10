"use client";

import React from "react";
import Link from "next/link";
import { ReportSummary, HistoryFilters } from "@/hooks/useReportHistory";

interface HistoryTableProps {
  reports: ReportSummary[];
  total: number;
  page: number;
  totalPages: number;
  setPage: (page: number) => void;
  filters: HistoryFilters;
  handleFilterChange: (key: keyof HistoryFilters, value: string) => void;
  isLoading: boolean;
  error: string | null;
}

export default function HistoryTable({
  reports,
  total,
  page,
  totalPages,
  setPage,
  filters,
  handleFilterChange,
  isLoading,
  error,
}: HistoryTableProps) {
  const getScoreColor = (val: number) => {
    if (val >= 80) return "text-emerald-400";
    if (val >= 50) return "text-amber-400";
    return "text-red-400";
  };

  return (
    <div className="w-full max-w-6xl space-y-6">
      {/* Filters Section */}
      <div className="glass p-6 rounded-3xl shadow-xl space-y-4 relative overflow-hidden">
        <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-indigo-500/20 to-transparent" />
        
        <div className="flex flex-col sm:flex-row gap-4">
          <div className="flex-1">
            <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block mb-1">Search Repository</label>
            <input
              type="text"
              value={filters.repository}
              onChange={(e) => handleFilterChange("repository", e.target.value)}
              placeholder="owner/repo"
              className="w-full px-4 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white placeholder-zinc-650 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all text-sm"
            />
          </div>
          
          <div>
            <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block mb-1">Severity Filter</label>
            <select
              value={filters.severity}
              onChange={(e) => handleFilterChange("severity", e.target.value)}
              className="w-full sm:w-40 px-4 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all text-sm appearance-none"
            >
              <option value="All">All Severities</option>
              <option value="Critical">Critical Issue</option>
              <option value="High">High Issue</option>
              <option value="Medium">Medium Issue</option>
              <option value="Low">Low Issue</option>
            </select>
          </div>

          <div>
            <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block mb-1">Start Date</label>
            <input
              type="date"
              value={filters.startDate}
              onChange={(e) => handleFilterChange("startDate", e.target.value)}
              className="w-full sm:w-40 px-4 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-zinc-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all text-sm"
            />
          </div>

          <div>
            <label className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider block mb-1">End Date</label>
            <input
              type="date"
              value={filters.endDate}
              onChange={(e) => handleFilterChange("endDate", e.target.value)}
              className="w-full sm:w-40 px-4 py-2 bg-zinc-950 border border-zinc-800 rounded-xl text-zinc-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all text-sm"
            />
          </div>
        </div>
      </div>

      {/* Table Section */}
      <div className="glass rounded-3xl shadow-xl relative overflow-hidden">
        <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-indigo-500/20 to-transparent" />
        
        {error && (
          <div className="p-4 bg-red-500/10 border-b border-red-500/20 text-red-400 text-sm">
            {error}
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-zinc-800 bg-zinc-950/50">
                <th className="px-6 py-4 text-xs font-semibold text-zinc-400 uppercase tracking-wider">Date</th>
                <th className="px-6 py-4 text-xs font-semibold text-zinc-400 uppercase tracking-wider">Repository</th>
                <th className="px-6 py-4 text-xs font-semibold text-zinc-400 uppercase tracking-wider">Quality Score</th>
                <th className="px-6 py-4 text-xs font-semibold text-zinc-400 uppercase tracking-wider">Findings</th>
                <th className="px-6 py-4 text-xs font-semibold text-zinc-400 uppercase tracking-wider text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-800/50">
              {isLoading ? (
                <tr>
                  <td colSpan={5} className="px-6 py-12 text-center">
                    <div className="flex flex-col items-center justify-center space-y-4">
                      <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
                      <p className="text-zinc-500 text-sm">Loading historical reports...</p>
                    </div>
                  </td>
                </tr>
              ) : reports.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-6 py-12 text-center text-zinc-500 text-sm italic">
                    No historical reports found matching your criteria.
                  </td>
                </tr>
              ) : (
                reports.map((report) => (
                  <tr key={report.report_id} className="hover:bg-white/[0.02] transition-colors">
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-zinc-300">
                      {new Date(report.timestamp).toLocaleDateString(undefined, { 
                        year: 'numeric', month: 'short', day: 'numeric',
                        hour: '2-digit', minute: '2-digit'
                      })}
                    </td>
                    <td className="px-6 py-4">
                      <div className="text-sm font-semibold text-white">{report.repository}</div>
                      {report.pr_url && (
                        <a href={report.pr_url} target="_blank" rel="noopener noreferrer" className="text-xs text-indigo-400 hover:underline truncate block max-w-[200px]">
                          View PR
                        </a>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`text-lg font-bold ${getScoreColor(report.summary.overall_score)}`}>
                        {report.summary.overall_score}
                      </span>
                      <span className="text-xs text-zinc-500 ml-1">/ 100</span>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-1.5 flex-wrap max-w-[200px]">
                        {report.summary.critical_count > 0 && (
                          <span className="px-1.5 py-0.5 rounded-md bg-red-500/10 border border-red-500/20 text-[10px] font-bold text-red-400">
                            {report.summary.critical_count} C
                          </span>
                        )}
                        {report.summary.high_count > 0 && (
                          <span className="px-1.5 py-0.5 rounded-md bg-orange-500/10 border border-orange-500/20 text-[10px] font-bold text-orange-400">
                            {report.summary.high_count} H
                          </span>
                        )}
                        {report.summary.medium_count > 0 && (
                          <span className="px-1.5 py-0.5 rounded-md bg-yellow-500/10 border border-yellow-500/20 text-[10px] font-bold text-yellow-400">
                            {report.summary.medium_count} M
                          </span>
                        )}
                        {(report.summary.critical_count === 0 && report.summary.high_count === 0 && report.summary.medium_count === 0) && (
                          <span className="text-xs text-zinc-500 italic">No major issues</span>
                        )}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-right">
                      <Link 
                        href={`/report/${report.report_id}`}
                        className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold rounded-xl bg-zinc-900 border border-zinc-700 text-white hover:bg-zinc-800 transition-colors shadow-sm"
                      >
                        View Report
                        <svg className="w-3.5 h-3.5 text-zinc-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                        </svg>
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Controls */}
        <div className="px-6 py-4 border-t border-zinc-800 bg-zinc-950/30 flex items-center justify-between">
          <p className="text-xs text-zinc-500">
            Showing <span className="font-semibold text-white">{reports.length > 0 ? (page - 1) * 10 + 1 : 0}</span> to <span className="font-semibold text-white">{Math.min(page * 10, total)}</span> of <span className="font-semibold text-white">{total}</span> results
          </p>
          
          <div className="flex gap-2">
            <button
              onClick={() => setPage(Math.max(1, page - 1))}
              disabled={page === 1 || isLoading}
              className="px-3 py-1.5 text-xs font-medium rounded-lg border border-zinc-800 text-zinc-300 hover:bg-zinc-900 disabled:opacity-50 disabled:pointer-events-none transition-colors"
            >
              Previous
            </button>
            <div className="px-3 py-1.5 text-xs font-medium text-zinc-400">
              Page {page} of {totalPages}
            </div>
            <button
              onClick={() => setPage(Math.min(totalPages, page + 1))}
              disabled={page === totalPages || isLoading || totalPages === 0}
              className="px-3 py-1.5 text-xs font-medium rounded-lg border border-zinc-800 text-zinc-300 hover:bg-zinc-900 disabled:opacity-50 disabled:pointer-events-none transition-colors"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
