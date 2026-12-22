import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextRequest, NextResponse } from "next/server";
import {
  assertNotCrossSite,
  jsonError,
  validateDownloadName,
  validateScenarioId,
} from "@/lib/fi/access";

const CONTENT_TYPES: Record<string, string> = {
  "verification_run_summary.json": "application/json; charset=utf-8",
  "owner_verification_results.json": "application/json; charset=utf-8",
  "owner_verification_results.csv": "text/csv; charset=utf-8",
  "verification_report.md": "text/markdown; charset=utf-8",
  "verification_report.html": "text/html; charset=utf-8",
  "trace_log.jsonl": "application/x-ndjson",
};

type RouteContext = {
  params: Promise<{ scenarioId: string; filename: string }>;
};

export async function GET(request: NextRequest, context: RouteContext) {
  try {
    assertNotCrossSite(request);
    const { scenarioId, filename } = await context.params;
    const scenario = validateScenarioId(scenarioId);
    const name = validateDownloadName(filename);
    const reportsRoot = path.resolve(process.cwd(), "public", "recon", "reports");
    const filePath = path.resolve(reportsRoot, scenario, name);
    if (!filePath.startsWith(reportsRoot + path.sep)) {
      return NextResponse.json(
        {
          error: "Unknown report file.",
          synthetic_data: true,
        },
        { status: 404 },
      );
    }
    const data = await readFile(filePath);
    return new NextResponse(data, {
      headers: {
        "Content-Type": CONTENT_TYPES[name] ?? "application/octet-stream",
        "Content-Disposition": `attachment; filename="${name}"`,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch (error) {
    const payload = jsonError(error);
    return NextResponse.json(payload.body, { status: payload.status });
  }
}
