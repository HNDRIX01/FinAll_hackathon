import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Inclusion — everyday finance (synthetic demo)",
  description: "Pay, save and grow: simulated wallet, savings, missions and a consent-based financial passport. Phase 2 synthetic demo.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
