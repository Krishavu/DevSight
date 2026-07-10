"use client";

import React from "react";
import { useSession } from "next-auth/react";
import { useRouter } from "next/navigation";
import HistoryTable from "@/components/HistoryTable";
import { useReportHistory } from "@/hooks/useReportHistory";

export default function HistoryPage() {
  const { data: session, status } = useSession();
  const router = useRouter();
  
  const {
    reports,
    total,
    page,
    totalPages,
    setPage,
    filters,
    handleFilterChange,
    isLoading,
    error
  } = useReportHistory();

  // Redirect to login if unauthenticated
  React.useEffect(() => {
    if (status === "unauthenticated") {
      router.push("/");
    }
  }, [status, router]);

  if (status === "loading") {
    return (
      <div className="min-h-screen bg-zinc-950 flex flex-col items-center justify-center space-y-4">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
        <p className="text-indigo-400 font-medium">Verifying Session...</p>
      </div>
    );
  }

  if (!session) return null;

  return (
    <div className="min-h-screen bg-[#09090b] text-white selection:bg-indigo-500/30 p-8">
      <div className="max-w-6xl mx-auto space-y-8 mt-10">
        
        {/* Header Section */}
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-400 text-xs font-semibold mb-2">
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            Review History
          </div>
          <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">
            Historical <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-400 to-purple-400">Reports</span>
          </h1>
          <p className="text-zinc-400 text-sm max-w-2xl">
            Browse and filter through past code review reports. Only repositories you have authorized access to are displayed here.
          </p>
        </div>

        {/* History Table */}
        <HistoryTable 
          reports={reports}
          total={total}
          page={page}
          totalPages={totalPages}
          setPage={setPage}
          filters={filters}
          handleFilterChange={handleFilterChange}
          isLoading={isLoading}
          error={error}
        />
        
      </div>
    </div>
  );
}
