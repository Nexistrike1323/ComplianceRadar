"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, getToken } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();

  useEffect(() => {
    apiFetch("/api/auth/setup-status")
      .then((res) => {
        if (!res.has_admin) {
          router.replace("/setup");
        } else if (!getToken()) {
          router.replace("/login");
        } else {
          router.replace("/dashboard");
        }
      })
      .catch(() => {
        router.replace("/login");
      });
  }, [router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 text-sm text-slate-500">
      Initializing ComplianceRadar...
    </div>
  );
}
