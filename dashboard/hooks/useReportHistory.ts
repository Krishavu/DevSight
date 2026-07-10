import { useState, useEffect, useCallback } from "react";

export interface ReportSummary {
  report_id: string;
  repository: string;
  pr_url?: string;
  timestamp: string;
  summary: {
    overall_score: number;
    critical_count: number;
    high_count: number;
    medium_count: number;
    low_count: number;
  };
}

export interface HistoryFilters {
  repository: string;
  startDate: string;
  endDate: string;
  severity: "All" | "Critical" | "High" | "Medium" | "Low";
}

export function useReportHistory() {
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [filters, setFilters] = useState<HistoryFilters>({
    repository: "",
    startDate: "",
    endDate: "",
    severity: "All",
  });

  const fetchReports = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const queryParams = new URLSearchParams({
        page: page.toString(),
        limit: "10",
      });

      if (filters.repository) queryParams.append("repository", filters.repository);
      if (filters.startDate) queryParams.append("startDate", filters.startDate);
      if (filters.endDate) queryParams.append("endDate", filters.endDate);
      if (filters.severity && filters.severity !== "All") queryParams.append("severity", filters.severity);

      const response = await fetch(`/api/history?${queryParams.toString()}`);
      if (!response.ok) {
        throw new Error("Failed to fetch reports");
      }

      const data = await response.json();
      setReports(data.reports || []);
      setTotal(data.total || 0);
      setTotalPages(data.totalPages || 1);
    } catch (err: any) {
      setError(err.message || "An error occurred fetching history.");
      setReports([]);
    } finally {
      setIsLoading(false);
    }
  }, [page, filters]);

  useEffect(() => {
    fetchReports();
  }, [fetchReports]);

  const handleFilterChange = (key: keyof HistoryFilters, value: string) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1); // Reset to first page on filter change
  };

  return {
    reports,
    total,
    page,
    totalPages,
    setPage,
    filters,
    handleFilterChange,
    isLoading,
    error,
    refresh: fetchReports,
  };
}
