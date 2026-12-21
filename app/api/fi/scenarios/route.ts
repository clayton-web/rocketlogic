import { NextResponse } from "next/server";
import { getCatalog } from "@/lib/fi/access";

export const dynamic = "force-static";

export function GET() {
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
