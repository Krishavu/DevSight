import { NextResponse } from "next/server";
import { getServerSession } from "next-auth";
import { authOptions } from "@/lib/auth";

export const dynamic = "force-dynamic";

export async function GET(req: Request, { params }: { params: { reportId: string } }) {
  const session = await getServerSession(authOptions);
  if (!session) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  try {
    const aiEngineUrl = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
    const response = await fetch(`${aiEngineUrl}/api/report/${params.reportId}`);

    if (!response.ok) {
      return NextResponse.json(
        { error: `Failed to fetch report: ${response.statusText}` },
        { status: response.status }
      );
    }

    const data = await response.json();

    // Verify repository access control
    if (session.accessToken) {
      const { getUserAccessibleRepositories } = await import("@/lib/github");
      const accessibleRepos = await getUserAccessibleRepositories(session.accessToken);
      
      const repoName = data.metadata?.repository;
      if (repoName && !accessibleRepos.has(repoName)) {
        return NextResponse.json(
          { error: "Forbidden: You do not have access to the repository for this report." },
          { status: 403 }
        );
      }
    }

    return NextResponse.json(data);
  } catch (err: any) {
    return NextResponse.json(
      { error: err.message || "Failed to communicate with AI Engine" },
      { status: 500 }
    );
  }
}
