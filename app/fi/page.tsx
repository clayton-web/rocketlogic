import type { Metadata } from "next";
import { DemoApp } from "@/components/fi/DemoApp";
import { ProductIntroduction } from "@/components/fi/ProductIntroduction";
import { SyntheticNotice } from "@/components/fi/SyntheticNotice";

export const metadata: Metadata = {
  title: "Rocket fi",
  description:
    "Rocket fi independently verifies proposed owner disbursements. The public demonstration uses synthetic data only and cannot approve or execute payments.",
  openGraph: {
    title: "Rocket fi",
    description:
      "Rocket fi independently verifies proposed owner disbursements. The public demonstration uses synthetic data only and cannot approve or execute payments.",
  },
  twitter: {
    title: "Rocket fi",
    description:
      "Rocket fi independently verifies proposed owner disbursements. The public demonstration uses synthetic data only and cannot approve or execute payments.",
  },
};

export default function RocketFiPage() {
  return (
    <div className="pt-14 md:pt-16">
      <SyntheticNotice />
      <ProductIntroduction />
      <DemoApp />
    </div>
  );
}
