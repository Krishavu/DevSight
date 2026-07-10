"use client";

import React from "react";
import { useJobStatus } from "@/hooks/useJobStatus";

interface AnalysisProgressProps {
  jobId: string;
  onCompleted: (reportId: string) => void;
  onFailed: (errorMessage: string) => void;
}

export default function AnalysisProgress({
  jobId,
  onCompleted,
  onFailed,
}: AnalysisProgressProps) {
  const { jobData, error } = useJobStatus(jobId, onCompleted, onFailed);

  const progress = jobData?.progress_percentage ?? 0;
  const currentStep = jobData?.current_step ?? "Initializing review job...";
  const status = jobData?.status ?? "queued";

  // Format step name for clean presentation
  const formatStepName = (step: string) => {
    return step
      .split("_")
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(" ");
  };

  const stepsList = [
    { key: "initializing", label: "Queueing & Setup" },
    { key: "retrieving_pr", label: "Fetching Diff from GitHub" },
    { key: "security_scanning", label: "OWASP Security Auditing" },
    { key: "complexity_analysis", label: "AST Complexity Analysis" },
    { key: "cve_lookup", label: "CVE Dependency Verification" },
    { key: "generating_report", label: "Generating Structured Report" },
  ];

  // Determine active steps
  const getCurrentStepIndex = () => {
    if (status === "queued") return 0;
    const step = jobData?.current_step || "";
    if (step.includes("github") || step.includes("diff") || step.includes("pr")) return 1;
    if (step.includes("security") || step.includes("vuln")) return 2;
    if (step.includes("complexity") || step.includes("nesting")) return 3;
    if (step.includes("cve") || step.includes("tavily") || step.includes("dependency")) return 4;
    if (step.includes("report") || step.includes("summary")) return 5;
    return 2; // Default to security
  };

  const currentStepIndex = getCurrentStepIndex();

  return (
    <div className="glass p-8 rounded-3xl shadow-2xl relative overflow-hidden max-w-xl w-full text-center">
      <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-indigo-500/20 to-transparent" />
      
      <div className="space-y-8">
        <div className="space-y-3">
          <h2 className="text-2xl font-bold text-white">Reviewing Code</h2>
          <p className="text-sm text-zinc-400">
            DevSight ReAct Agent is executing security and quality analyzers.
          </p>
        </div>

        {/* Pulsing circular indicator */}
        <div className="relative flex items-center justify-center h-40 w-40 mx-auto">
          {/* Pulsing glow ring */}
          <div className="absolute inset-0 rounded-full bg-indigo-500/10 animate-ping pointer-events-none" />
          
          <svg className="w-full h-full transform -rotate-90">
            <circle
              cx="80"
              cy="80"
              r="70"
              className="text-zinc-900"
              strokeWidth="6"
              stroke="currentColor"
              fill="transparent"
            />
            <circle
              cx="80"
              cy="80"
              r="70"
              className="text-indigo-500 transition-all duration-500 ease-out"
              strokeWidth="6"
              strokeDasharray={`${2 * Math.PI * 70}`}
              strokeDashoffset={`${2 * Math.PI * 70 * (1 - progress / 100)}`}
              strokeLinecap="round"
              stroke="currentColor"
              fill="transparent"
            />
          </svg>

          <div className="absolute flex flex-col items-center justify-center">
            <span className="text-3xl font-extrabold text-white tracking-tight">{progress}%</span>
            <span className="text-[10px] uppercase font-bold tracking-wider text-indigo-400 mt-1">Progress</span>
          </div>
        </div>

        {/* Current Active Step */}
        <div className="space-y-2">
          <div className="text-xs font-semibold text-indigo-400 uppercase tracking-widest">Active Step</div>
          <div className="text-base font-semibold text-white truncate max-w-md mx-auto">
            {formatStepName(currentStep)}
          </div>
          {jobData?.estimated_time_seconds && (
            <div className="text-xs text-zinc-500">
              Estimated remaining time: ~{jobData.estimated_time_seconds} seconds
            </div>
          )}
        </div>

        {/* Step stages visualizer */}
        <div className="border-t border-zinc-900 pt-6 text-left max-w-sm mx-auto space-y-4">
          {stepsList.map((step, idx) => {
            const isCompleted = idx < currentStepIndex;
            const isActive = idx === currentStepIndex && status !== "failed";
            
            return (
              <div key={step.key} className="flex items-center gap-3">
                {isCompleted ? (
                  <div className="h-5 w-5 rounded-full bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400 text-xs shrink-0">
                    ✓
                  </div>
                ) : isActive ? (
                  <div className="h-5 w-5 rounded-full bg-indigo-500/10 border border-indigo-500/30 flex items-center justify-center shrink-0">
                    <div className="h-1.5 w-1.5 rounded-full bg-indigo-500 animate-pulse" />
                  </div>
                ) : (
                  <div className="h-5 w-5 rounded-full bg-zinc-950 border border-zinc-900 flex items-center justify-center shrink-0" />
                )}
                
                <span
                  className={`text-xs font-medium transition-colors duration-200 ${
                    isActive ? "text-indigo-400" : isCompleted ? "text-zinc-300" : "text-zinc-600"
                  }`}
                >
                  {step.label}
                </span>
              </div>
            );
          })}
        </div>

        {(error || status === "failed") && (
          <div className="flex items-start gap-3 p-4 rounded-2xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm text-left">
            <svg className="w-5 h-5 shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <div>
              <div className="font-semibold">Analysis Failed</div>
              <div className="text-xs text-red-400/80 mt-1">
                {error || jobData?.error_message || "An unexpected error occurred during review execution."}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
