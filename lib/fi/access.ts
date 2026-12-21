import { catalog, runs } from "@/lib/fi/generated";
import {
  ALLOWED_DOWNLOADS,
  DOWNLOAD_NAME_RE,
  SCENARIO_ID_RE,
  type CatalogPayload,
  type DemoRun,
} from "@/lib/fi/types";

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
  if (!(value in runs)) {
    throw new FiInputError("Unknown scenario.", 404);
  }
  return value;
}

export function getRun(scenarioId: unknown): DemoRun {
  const value = validateScenarioId(scenarioId);
  return runs[value] as DemoRun;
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
