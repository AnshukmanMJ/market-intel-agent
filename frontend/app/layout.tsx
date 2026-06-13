import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Market Intel — Competitive Intelligence Research",
  description:
    "Multi-agent competitive intelligence platform. Research any company with AI-powered analysis across financials, patents, news, and competitive landscape.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
