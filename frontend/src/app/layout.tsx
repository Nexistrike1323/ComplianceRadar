import type { Metadata } from "next";
import "./globals.css";
import { ThemeProvider } from "@/components/theme/ThemeProvider";

export const metadata: Metadata = {
  title: "ComplianceRadar — AI-Powered B2B GTM Intelligence",
  description: "Enterprise B2B GTM Intelligence, Buying-Intent Detection & Sales Automation Platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased bg-app text-ink-primary">
        <ThemeProvider>{children}</ThemeProvider>
      </body>
    </html>
  );
}
