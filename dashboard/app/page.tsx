"use client";

import React, { useState } from "react";
import Link from "next/link";
import { signOut, useSession } from "next-auth/react";
import SubmitPRForm from "@/components/SubmitPRForm";
import AnalysisProgress from "@/components/AnalysisProgress";
import ReportViewer from "@/components/ReportViewer";

export default function Home() {
  const { data: session, status } = useSession();
  const [jobId, setJobId] = useState<string | null>(null);
  const [reportId, setReportId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090b]">
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-indigo-500 border-t-transparent"></div>
      </div>
    );
  }

  const handleReset = () => {
    setJobId(null);
    setReportId(null);
    setErrorMsg(null);
  };

  const handleJobFailed = (msg: string) => {
    setJobId(null);
    setErrorMsg(msg);
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#09090b] text-white">
      {/* Header bar */}
      <header className="border-b border-zinc-900 bg-[#09090b]/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center text-indigo-500">
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
            </div>
            <span className="font-extrabold text-lg tracking-tight bg-clip-text text-transparent bg-gradient-to-r from-white to-zinc-400">
              DevSight
            </span>
          </div>

          <div className="flex items-center gap-4">
            <Link
              href="/history"
              className="px-4 py-2 text-xs font-semibold rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 hover:bg-indigo-500/20 transition-all duration-200 hidden sm:inline-flex items-center gap-2"
            >
              <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              Review History
            </Link>

            <div className="flex items-center gap-3 border-l border-r border-zinc-800 px-4">
              {session?.user?.image ? (
                <img
                  src={session.user.image}
                  alt={session.user.name || "User"}
                  className="w-8 h-8 rounded-lg border border-indigo-500/30 object-cover"
                />
              ) : (
                <div className="w-8 h-8 rounded-lg bg-zinc-800 flex items-center justify-center text-[10px] font-bold text-zinc-400">
                  DS
                </div>
              )}
              <span className="text-xs font-semibold text-zinc-300 hidden sm:inline">
                {session?.user?.name}
              </span>
            </div>

            <button
              onClick={() => signOut({ callbackUrl: "/login" })}
              className="text-xs font-semibold text-zinc-400 hover:text-white transition-colors"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      {/* Main content workspace */}
      <main className="flex-1 flex flex-col items-center justify-center p-6 relative overflow-hidden">
        {/* Decorative background blobs (only visible when not viewing full reports) */}
        {!reportId && (
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[500px] rounded-full bg-indigo-500/5 blur-[120px] pointer-events-none" />
        )}

        <div className="w-full flex justify-center">
          {reportId ? (
            <ReportViewer reportId={reportId} onReset={handleReset} />
          ) : jobId ? (
            <AnalysisProgress
              jobId={jobId}
              onCompleted={setReportId}
              onFailed={handleJobFailed}
            />
          ) : (
            <div className="flex flex-col items-center w-full max-w-xl space-y-6">
              {errorMsg && (
                <div className="flex items-start gap-3 p-4 rounded-2xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm w-full text-left">
                  <svg className="w-5 h-5 shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                  </svg>
                  <div>
                    <span className="font-semibold block">Previous Analysis Failed</span>
                    <span className="text-xs text-red-400/80">{errorMsg}</span>
                  </div>
                </div>
              )}
              
              <SubmitPRForm onSuccess={setJobId} />
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
