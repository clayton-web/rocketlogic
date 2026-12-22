import { NextRequest, NextResponse } from "next/server";
import { assertNotCrossSite, FiInputError, getRun, jsonError } from "@/lib/fi/access";

const MAX_BODY_BYTES = 16_384;

export async function POST(request: NextRequest) {
  try {
    assertNotCrossSite(request);
    const contentType = (request.headers.get("content-type") || "")
      .split(";")[0]
      .trim()
      .toLowerCase();
    if (contentType !== "application/json") {
      throw new FiInputError("Verification requests must use JSON.", 415);
    }

    const raw = await request.text();
    if (!raw) {
      throw new FiInputError("Request body is required.");
    }
    if (raw.length > MAX_BODY_BYTES) {
      throw new FiInputError("Request body is too large.");
    }

    let body: unknown;
    try {
      body = JSON.parse(raw);
    } catch {
      throw new FiInputError("Request body must be valid JSON.");
    }
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      throw new FiInputError("Request body must be a JSON object.");
    }

    const record = body as Record<string, unknown>;
    const keys = Object.keys(record);
    if (keys.length !== 1 || keys[0] !== "scenario_id") {
      throw new FiInputError(
        "Verification accepts only a bundled synthetic scenario identifier.",
      );
    }

    return NextResponse.json(getRun(record.scenario_id), {
      headers: {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch (error) {
    const payload = jsonError(error);
    return NextResponse.json(payload.body, { status: payload.status });
  }
}

export function GET() {
  return methodNotAllowed();
}

export function PUT() {
  return methodNotAllowed();
}

export function PATCH() {
  return methodNotAllowed();
}

export function DELETE() {
  return methodNotAllowed();
}

function methodNotAllowed() {
  return NextResponse.json(
    {
      error: "This demonstration does not support that request.",
      synthetic_data: true,
    },
    { status: 405 },
  );
}
