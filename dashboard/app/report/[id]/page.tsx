"use client";

import React from "react";
import { useSession } from "next-auth/react";
import { useRouter } from "next/navigation";
import ReportViewer from "@/components/ReportViewer";

export default function ReportDetailPage({ params }: { params: { id: string } }) {
  const { status } = useSession();
  const router = useRouter();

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

  if (status === "unauthenticated") return null;

  return (
    <div className="min-h-screen bg-[#09090b] text-white selection:bg-indigo-500/30 p-8 flex flex-col items-center">
      <div className="w-full max-w-4xl mt-10">
        <ReportViewer 
          reportId={params.id} 
          onReset={() => router.push("/history")} 
        />
      </div>
    </div>
  );
}
