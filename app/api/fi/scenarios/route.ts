import { NextRequest, NextResponse } from "next/server";
import { assertNotCrossSite, getCatalog, jsonError } from "@/lib/fi/access";

export function GET(request: NextRequest) {
  try {
    assertNotCrossSite(request);
  } catch (error) {
    const payload = jsonError(error);
    return NextResponse.json(payload.body, { status: payload.status });
  }
  return NextResponse.json(getCatalog(), {
    headers: {
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}

export function POST() {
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
