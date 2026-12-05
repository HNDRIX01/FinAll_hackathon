import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Inclusion — financial passport (synthetic demo)",
  description: "Recover the past. Recognize the present. Build the future. Phase 1 synthetic demo.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full">{children}</body>
    </html>
  );
}
