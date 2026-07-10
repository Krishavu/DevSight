"use client";

import React, { useState } from "react";

interface FindingCardProps {
  finding: {
    finding_id: string;
    severity?: string;
    category?: string;
    title?: string;
    description: string;
    file: string;
    line: number;
    code_snippet?: string;
    remediation?: string;
    // Complexity finding specific fields
    function_name?: string;
    cyclomatic_complexity?: number;
    nesting_depth?: number;
    lines_of_code?: number;
    flags?: string[];
    // Bug pattern specific fields
    pattern?: string;
    suggestion?: string;
  };
  type: "security" | "complexity" | "bug";
}

export default function FindingCard({ finding, type }: FindingCardProps) {
  const [isOpen, setIsOpen] = useState(false);

  const getSeverityStyles = (severity: string = "Low") => {
    switch (severity.toLowerCase()) {
      case "critical":
        return "bg-red-500/10 text-red-400 border border-red-500/25";
      case "high":
        return "bg-orange-500/10 text-orange-400 border border-orange-500/25";
      case "medium":
        return "bg-yellow-500/10 text-yellow-400 border border-yellow-500/25";
      case "low":
      default:
        return "bg-sky-500/10 text-sky-400 border border-sky-500/25";
    }
  };

  const isSecurity = type === "security";
  const isComplexity = type === "complexity";
  const isBug = type === "bug";

  // Determine finding title
  const title = finding.title || finding.function_name || finding.pattern || "Review Finding";
  const severity = finding.severity || (finding.flags && finding.flags.length > 0 ? "High" : "Low");

  return (
    <div className="glass rounded-2xl overflow-hidden transition-all duration-200 hover:border-zinc-800 shadow-lg">
      {/* Header (always visible) */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between p-5 text-left transition-colors hover:bg-white/[0.01]"
      >
        <div className="flex items-center gap-4 min-w-0 pr-4">
          {/* Status color indicator */}
          <span className="shrink-0 flex items-center">
            {isSecurity && (
              <span className={`text-[10px] uppercase font-bold tracking-wider px-2.5 py-1 rounded-md ${getSeverityStyles(severity)}`}>
                {severity}
              </span>
            )}
            {isComplexity && (
              <span className="text-[10px] uppercase font-bold tracking-wider px-2.5 py-1 rounded-md bg-amber-500/10 text-amber-400 border border-amber-500/25">
                Complexity
              </span>
            )}
            {isBug && (
              <span className="text-[10px] uppercase font-bold tracking-wider px-2.5 py-1 rounded-md bg-purple-500/10 text-purple-400 border border-purple-500/25">
                Bug Pattern
              </span>
            )}
          </span>

          <div className="min-w-0">
            <h4 className="text-sm font-bold text-white truncate max-w-lg">
              {isComplexity ? `Refactor: ${title}()` : title}
            </h4>
            <p className="text-xs text-zinc-500 truncate max-w-md mt-0.5">
              {finding.file}:{finding.line}
            </p>
          </div>
        </div>

        <div className="shrink-0 text-zinc-400">
          <svg
            className={`w-5 h-5 transform transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
          </svg>
        </div>
      </button>

      {/* Expanded Content */}
      {isOpen && (
        <div className="px-5 pb-6 border-t border-zinc-900 pt-5 bg-black/15 space-y-4">
          <div className="space-y-1">
            <h5 className="text-[11px] font-bold text-zinc-400 uppercase tracking-wider">Description</h5>
            <p className="text-sm text-zinc-300 leading-relaxed">
              {finding.description}
            </p>
          </div>

          {/* Complexity details */}
          {isComplexity && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 p-4 rounded-xl bg-zinc-950 border border-zinc-800 text-center">
              <div>
                <div className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Cyclomatic Complexity</div>
                <div className="text-lg font-bold text-white mt-1">{finding.cyclomatic_complexity}</div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Nesting Depth</div>
                <div className="text-lg font-bold text-white mt-1">{finding.nesting_depth}</div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Lines of Code</div>
                <div className="text-lg font-bold text-white mt-1">{finding.lines_of_code}</div>
              </div>
              <div>
                <div className="text-[10px] font-semibold text-zinc-500 uppercase tracking-wider">Flags</div>
                <div className="flex flex-wrap gap-1 justify-center mt-1">
                  {finding.flags && finding.flags.length > 0 ? (
                    finding.flags.map((flag) => (
                      <span key={flag} className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-red-500/10 text-red-400 border border-red-500/20">
                        {flag}
                      </span>
                    ))
                  ) : (
                    <span className="text-xs text-zinc-500 italic">None</span>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Code snippet */}
          {finding.code_snippet && (
            <div className="space-y-1">
              <h5 className="text-[11px] font-bold text-zinc-400 uppercase tracking-wider">Code Context</h5>
              <div className="bg-zinc-950 border border-zinc-850 p-4 rounded-xl overflow-x-auto shadow-inner">
                <pre className="text-xs text-zinc-300 font-mono">
                  <code>{finding.code_snippet}</code>
                </pre>
              </div>
            </div>
          )}

          {/* Remediation guidance */}
          {(finding.remediation || finding.suggestion) && (
            <div className="space-y-1">
              <h5 className="text-[11px] font-bold text-zinc-400 uppercase tracking-wider">Remediation Guidance</h5>
              <div className="p-4 rounded-xl bg-indigo-500/5 border border-indigo-500/10 text-sm text-indigo-300">
                {finding.remediation || finding.suggestion}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
