import type { NextRequest } from "next/server";
import { catalog, runs } from "@/lib/fi/generated";
import {
  ALLOWED_DOWNLOADS,
  DOWNLOAD_NAME_RE,
  SCENARIO_ID_RE,
  type CatalogPayload,
  type DemoRun,
} from "@/lib/fi/types";

const scenarioRuns = new Map<string, DemoRun>(
  Object.entries(runs as Record<string, DemoRun>),
);

const SAFE_FETCH_SITES = new Set(["same-origin", "none"]);

export class FiInputError extends Error {
  status: number;
  details: string[];

  constructor(message: string, status = 400, details: string[] = []) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

export function getCatalog(): CatalogPayload {
  return catalog as CatalogPayload;
}

export function validateScenarioId(scenarioId: unknown): string {
  if (typeof scenarioId !== "string" || !scenarioId.trim()) {
    throw new FiInputError("A scenario identifier is required.");
  }
  const value = scenarioId.trim();
  if (!SCENARIO_ID_RE.test(value)) {
    throw new FiInputError("Unknown or invalid scenario.");
  }
  if (!scenarioRuns.has(value)) {
    throw new FiInputError("Unknown scenario.", 404);
  }
  return value;
}

export function getRun(scenarioId: unknown): DemoRun {
  const value = validateScenarioId(scenarioId);
  const run = scenarioRuns.get(value);
  if (!run) {
    throw new FiInputError("Unknown scenario.", 404);
  }
  return run;
}

export function assertNotCrossSite(request: NextRequest): void {
  const site = request.headers.get("sec-fetch-site");
  if (site !== null && !SAFE_FETCH_SITES.has(site.trim().toLowerCase())) {
    throw new FiInputError("Cross-site requests are refused.", 403);
  }
  const origin = request.headers.get("origin");
  if (origin === null) {
    return;
  }
  const originHost = hostFromOrigin(origin);
  const servedHost = publicHost(request);
  if (!originHost || !servedHost || originHost !== servedHost) {
    throw new FiInputError("Cross-site requests are refused.", 403);
  }
}

function publicHost(request: NextRequest): string {
  const forwarded = request.headers.get("x-forwarded-host");
  const raw = (forwarded ?? request.headers.get("host") ?? "").split(",")[0] ?? "";
  return normalizeHost(raw);
}

function hostFromOrigin(origin: string): string | null {
  try {
    const url = new URL(origin);
    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return null;
    }
    return normalizeHost(url.host);
  } catch {
    return null;
  }
}

function normalizeHost(host: string): string {
  const value = host.trim().toLowerCase();
  if (value.endsWith(":80") || value.endsWith(":443")) {
    return value.slice(0, value.lastIndexOf(":"));
  }
  return value;
}

export function validateDownloadName(name: unknown): string {
  if (typeof name !== "string" || !DOWNLOAD_NAME_RE.test(name)) {
    throw new FiInputError("Unknown report file.", 404);
  }
  if (!ALLOWED_DOWNLOADS.includes(name as (typeof ALLOWED_DOWNLOADS)[number])) {
    throw new FiInputError("Unknown report file.", 404);
  }
  return name;
}

export function jsonError(error: unknown) {
  if (error instanceof FiInputError) {
    return {
      status: error.status,
      body: {
        error: error.message,
        details: error.details,
        synthetic_data: true,
      },
    };
  }
  return {
    status: 500,
    body: {
      error: "The demonstration could not complete this request.",
      synthetic_data: true,
    },
  };
}
