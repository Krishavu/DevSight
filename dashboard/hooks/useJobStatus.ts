import { useEffect, useState, useRef } from "react";

export interface JobStatusData {
  job_id: string;
  status: "queued" | "processing" | "completed" | "failed";
  progress_percentage: number;
  current_step?: string;
  report_id?: string;
  error_message?: string;
  estimated_time_seconds?: number;
}

export function useJobStatus(
  jobId: string | null,
  onCompleted?: (reportId: string) => void,
  onFailed?: (errorMessage: string) => void
) {
  const [jobData, setJobData] = useState<JobStatusData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const intervalRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    if (!jobId) {
      setJobData(null);
      setError(null);
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError(null);

    const checkStatus = async () => {
      try {
        const response = await fetch(`/api/job-status/${jobId}`);
        if (!response.ok) {
          throw new Error(`Failed to fetch job status: ${response.statusText}`);
        }
        const data: JobStatusData = await response.json();
        setJobData(data);
        setIsLoading(false);

        if (data.status === "completed") {
          if (intervalRef.current) clearInterval(intervalRef.current);
          if (onCompleted && data.report_id) {
            onCompleted(data.report_id);
          }
        } else if (data.status === "failed") {
          if (intervalRef.current) clearInterval(intervalRef.current);
          if (onFailed) {
            onFailed(data.error_message || "Job analysis failed");
          }
        }
      } catch (err: any) {
        setError(err.message || "An error occurred while polling status");
        setIsLoading(false);
        if (intervalRef.current) clearInterval(intervalRef.current);
      }
    };

    // Run first check immediately
    checkStatus();

    // Set up polling every 2 seconds
    intervalRef.current = setInterval(checkStatus, 2000);

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
    };
  }, [jobId, onCompleted, onFailed]);

  return { jobData, isLoading, error };
}
