import { NextResponse } from "next/server";
import { getServerSession } from "next-auth";
import { authOptions } from "@/lib/auth";
import clientPromise from "@/lib/mongodb";
import { getUserAccessibleRepositories } from "@/lib/github";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  try {
    const session = await getServerSession(authOptions);
    if (!session || !session.accessToken) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }

    // 1. Enforce Repository Access Control (Requirement 9.10)
    const accessibleRepos = await getUserAccessibleRepositories(session.accessToken);
    if (accessibleRepos.size === 0) {
      return NextResponse.json({ reports: [], total: 0 });
    }

    // 2. Parse Query Parameters
    const url = new URL(req.url);
    const searchRepo = url.searchParams.get("repository");
    const startDate = url.searchParams.get("startDate");
    const endDate = url.searchParams.get("endDate");
    const severity = url.searchParams.get("severity");
    const page = parseInt(url.searchParams.get("page") || "1", 10);
    const limit = parseInt(url.searchParams.get("limit") || "10", 10);
    const skip = (page - 1) * limit;

    // 3. Construct MongoDB Filter Query
    const query: any = {
      repository: { $in: Array.from(accessibleRepos) }
    };

    if (searchRepo) {
      // Allow case-insensitive partial match within authorized repos
      query.repository.$regex = searchRepo;
      query.repository.$options = "i";
    }

    if (startDate || endDate) {
      query.timestamp = {};
      if (startDate) query.timestamp.$gte = new Date(startDate);
      if (endDate) query.timestamp.$lte = new Date(endDate);
    }

    if (severity && !severity.includes("All")) {
      // This grabs just the first word (e.g., turns "Low Issue" into "low")
      const severityLevel = severity.split(" ")[0].toLowerCase();
      const field = `summary.${severityLevel}_count`;
      query[field] = { $gt: 0 };
    }

    console.log("--- DIAGNOSTIC CHECK ---");
    console.log("1. Accessible Repos from GitHub:", Array.from(accessibleRepos));
    console.log("2. Total Repos Found:", accessibleRepos.size);
    console.log("3. The Exact MongoDB Query:", JSON.stringify(query, null, 2));
    console.log("------------------------");

    // 4. Query MongoDB
    const client = await clientPromise;
    const db = client.db(process.env.MONGODB_DATABASE || "devsight");

    const reportsCollection = db.collection("reports");

    const total = await reportsCollection.countDocuments(query);
    const reports = await reportsCollection
      .find(query)
      .sort({ timestamp: -1 })
      .skip(skip)
      .limit(limit)
      // Exclude heavy fields to keep payload small for list view
      .project({
        report_id: 1,
        repository: 1,
        pr_url: 1,
        timestamp: 1,
        "summary.overall_score": 1,
        "summary.critical_count": 1,
        "summary.high_count": 1,
        "summary.medium_count": 1,
        "summary.low_count": 1,
      })
      .toArray();

    return NextResponse.json({
      reports,
      total,
      page,
      totalPages: Math.ceil(total / limit)
    });
  } catch (error: any) {
    console.error("Error fetching report history:", error);
    return NextResponse.json({ error: "Internal Server Error" }, { status: 500 });
  }
}
