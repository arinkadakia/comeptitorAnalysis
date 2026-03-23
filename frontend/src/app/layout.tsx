import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/contexts/AuthContext";
import { RouteGuard } from "@/components/auth/RouteGuard";
import { AppShell } from "@/components/layout/AppShell";

export const metadata: Metadata = {
  title: "ResearchOS — Competitor Analysis Platform",
  description: "Multi-agent competitor research and strategic intelligence",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <RouteGuard>
            <AppShell>{children}</AppShell>
          </RouteGuard>
        </AuthProvider>
      </body>
    </html>
  );
}
