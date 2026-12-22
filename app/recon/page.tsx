import type { Metadata } from "next";
import { DemoApp } from "@/components/fi/DemoApp";
import { ProductIntroduction } from "@/components/fi/ProductIntroduction";
import { SyntheticNotice } from "@/components/fi/SyntheticNotice";

export const metadata: Metadata = {
  title: "Rocket Recon",
  description:
    "Rocket Recon independently verifies proposed owner disbursements. The public demonstration uses synthetic data only and cannot approve or execute payments.",
  openGraph: {
    title: "Rocket Recon",
    description:
      "Rocket Recon independently verifies proposed owner disbursements. The public demonstration uses synthetic data only and cannot approve or execute payments.",
  },
  twitter: {
    title: "Rocket Recon",
    description:
      "Rocket Recon independently verifies proposed owner disbursements. The public demonstration uses synthetic data only and cannot approve or execute payments.",
  },
};

export default function RocketReconPage() {
  return (
    <div className="pt-14 md:pt-16">
      <SyntheticNotice />
      <ProductIntroduction />
      <DemoApp />
    </div>
  );
}
