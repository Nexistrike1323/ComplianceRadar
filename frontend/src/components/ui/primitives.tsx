"use client";
import React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { AlertCircle, ChevronRight } from "lucide-react";

export function PageHeader({
  title,
  subtitle,
  breadcrumbs,
  actions,
}: {
  title: string;
  subtitle?: string;
  breadcrumbs?: { label: string; href?: string }[];
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        {breadcrumbs && breadcrumbs.length > 0 && (
          <div className="flex items-center gap-1.5 text-xs text-ink-muted mb-1.5">
            {breadcrumbs.map((b, idx) => (
              <React.Fragment key={idx}>
                {idx > 0 && <ChevronRight className="w-3 h-3" />}
                {b.href ? (
                  <Link href={b.href} className="hover:text-ink-primary transition-colors">
                    {b.label}
                  </Link>
                ) : (
                  <span className="text-ink-secondary font-medium">{b.label}</span>
                )}
              </React.Fragment>
            ))}
          </div>
        )}
        <h1 className="text-2xl font-bold tracking-tight text-ink-primary">{title}</h1>
        {subtitle && <p className="text-xs sm:text-sm text-ink-secondary mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`bg-surface border border-subtle rounded-xl shadow-sm transition-colors ${className}`}>
      {(title || action) && (
        <div className="px-5 py-3.5 border-b border-subtle flex items-center justify-between gap-4">
          <div>
            {title && <h3 className="text-sm font-semibold text-ink-primary">{title}</h3>}
            {subtitle && <p className="text-xs text-ink-muted mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  );
}

export function Badge({
  children,
  variant = "neutral",
}: {
  children: React.ReactNode;
  variant?: "hot" | "warm" | "cold" | "success" | "warning" | "danger" | "neutral" | "demo" | "info";
}) {
  const styles: Record<string, string> = {
    hot: "bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/25",
    warm: "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-500/25",
    cold: "bg-sky-500/10 text-sky-700 dark:text-sky-400 border-sky-500/25",
    success: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/25",
    warning: "bg-amber-500/10 text-amber-700 dark:text-amber-400 border-amber-500/25",
    danger: "bg-red-500/10 text-red-700 dark:text-red-400 border-red-500/25",
    info: "bg-blue-500/10 text-blue-700 dark:text-blue-400 border-blue-500/25",
    demo: "bg-purple-500/10 text-purple-700 dark:text-purple-300 border-purple-500/25",
    neutral: "bg-elevated text-ink-secondary border-subtle",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${styles[variant] || styles.neutral}`}>
      {children}
    </span>
  );
}

export function tierVariant(tier?: string): "hot" | "warm" | "cold" | "neutral" {
  if (tier === "Hot") return "hot";
  if (tier === "Warm") return "warm";
  if (tier === "Cold") return "cold";
  return "neutral";
}

export function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="bg-surface border border-subtle rounded-xl p-4 shadow-sm hover:border-strong transition-colors"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-ink-muted uppercase tracking-wider">{label}</span>
        {icon && <span className="text-ink-muted">{icon}</span>}
      </div>
      <div className="mt-2 text-2xl font-bold tracking-tight text-ink-primary">{value}</div>
      {hint && <div className="mt-1 text-[11px] text-ink-secondary">{hint}</div>}
    </motion.div>
  );
}

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  size?: "sm" | "md";
}) {
  const vStyles: Record<string, string> = {
    primary: "bg-accent hover:bg-accent-hover text-white shadow-sm",
    secondary: "bg-surface hover:bg-elevated text-ink-primary border border-subtle",
    danger: "bg-red-600 hover:bg-red-700 text-white",
    ghost: "hover:bg-elevated text-ink-secondary",
  };
  const sStyles: Record<string, string> = {
    sm: "px-2.5 py-1.5 text-xs",
    md: "px-4 py-2 text-xs",
  };
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition-colors disabled:opacity-50 ${vStyles[variant]} ${sStyles[size]} ${className}`}
    />
  );
}

export const inputClass =
  "w-full px-3 py-2 rounded-lg text-xs bg-surface border border-subtle text-ink-primary placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-accent/40 focus:border-accent transition-colors";

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="p-10 text-center text-sm text-ink-muted flex flex-col items-center gap-2">
      <div className="w-5 h-5 border-2 border-accent border-t-transparent rounded-full animate-spin" />
      <span>{label}</span>
    </div>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/25 text-xs text-red-600 dark:text-red-400 flex items-center gap-2">
      <AlertCircle className="w-4 h-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="p-8 text-center border border-dashed border-subtle rounded-xl bg-elevated/40">
      <div className="text-sm font-medium text-ink-primary">{title}</div>
      <div className="text-xs text-ink-muted mt-1">{description}</div>
    </div>
  );
}
