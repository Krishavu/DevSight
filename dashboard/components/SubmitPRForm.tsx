"use client";

import React, { useState } from "react";
import { validatePrUrl } from "@/utils/validation";

interface SubmitPRFormProps {
  onSuccess: (jobId: string) => void;
}

export default function SubmitPRForm({ onSuccess }: SubmitPRFormProps) {
  const [prUrl, setPrUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    // 1. Client-side validation
    const trimmedUrl = prUrl.trim();
    if (!trimmedUrl) {
      setError("Please enter a Pull Request URL.");
      return;
    }

    if (!validatePrUrl(trimmedUrl)) {
      setError(
        "Invalid GitHub PR URL format. Expected: https://github.com/{owner}/{repo}/pull/{number}"
      );
      return;
    }

    setIsSubmitting(true);

    // 2. Submit to API endpoint
    try {
      const response = await fetch("/api/analyze-pr", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          pr_url: trimmedUrl,
          async_mode: true,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || data.error || "Failed to submit PR for analysis.");
      }

      if (data.job_id) {
        onSuccess(data.job_id);
      } else {
        throw new Error("No Job ID returned from the server.");
      }
    } catch (err: any) {
      setError(err.message || "An unexpected error occurred.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="glass p-8 rounded-3xl shadow-2xl relative overflow-hidden transition-all duration-300 hover:border-zinc-700/50 max-w-xl w-full">
      <div className="absolute top-0 left-0 w-full h-[1px] bg-gradient-to-r from-transparent via-indigo-500/20 to-transparent" />
      
      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-xl font-bold text-white">Start a Code Review</h2>
          <p className="text-sm text-zinc-400">
            Submit a GitHub Pull Request URL to perform an automated code quality & security audit.
          </p>
        </div>

        <div className="space-y-2">
          <label htmlFor="pr-url" className="text-xs font-semibold text-zinc-400 uppercase tracking-wider block">
            GitHub Pull Request URL
          </label>
          <div className="relative rounded-2xl shadow-sm">
            <input
              type="text"
              id="pr-url"
              value={prUrl}
              onChange={(e) => setPrUrl(e.target.value)}
              placeholder="https://github.com/owner/repo/pull/123"
              disabled={isSubmitting}
              className="block w-full px-5 py-4 bg-zinc-950 border border-zinc-800 rounded-2xl text-white placeholder-zinc-650 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent transition-all duration-200 text-sm disabled:opacity-50"
            />
          </div>
        </div>

        {error && (
          <div className="flex items-start gap-3 p-4 rounded-2xl bg-red-500/10 border border-red-500/20 text-red-400 text-sm">
            <svg className="w-5 h-5 shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span>{error}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={isSubmitting}
          className="relative w-full flex items-center justify-center gap-2 px-5 py-4 text-sm font-semibold rounded-2xl bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white shadow-lg shadow-indigo-500/25 transition-all duration-200 active:scale-[0.98] disabled:opacity-50 disabled:pointer-events-none"
        >
          {isSubmitting ? (
            <>
              <div className="h-5 w-5 animate-spin rounded-full border-2 border-white border-t-transparent" />
              <span>Analyzing Pull Request...</span>
            </>
          ) : (
            <>
              <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14 5l7 7m0 0l-7 7m7-7H3" />
              </svg>
              <span>Submit for Review</span>
            </>
          )}
        </button>
      </form>
    </div>
  );
}
