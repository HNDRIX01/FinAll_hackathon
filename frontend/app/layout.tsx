import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Inclusion — everyday finance (synthetic demo)",
  description: "Pay, save and grow: simulated wallet, savings, missions and a consent-based financial passport. Phase 2 synthetic demo.",
};

export const viewport: Viewport = { themeColor: "#fcfaee" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <head>
        <link rel="preload" href="/fonts/atkinson-hyperlegible-next-latin.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
      </head>
      <body className="min-h-full">{children}</body>
    </html>
  );
}
