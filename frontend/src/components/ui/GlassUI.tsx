import React from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const SLOT_TIME_LABELS = [
  "09:00 – 10:00",
  "10:00 – 11:00",
  "11:15 – 12:15",
  "12:15 – 13:15",
  "14:00 – 15:00",
  "15:00 – 16:00",
  "16:00 – 17:00",
  "17:00 – 18:00",
];

export function GlassCard({
  children,
  className,
  hover = false,
}: {
  children: React.ReactNode;
  className?: string;
  hover?: boolean;
}) {
  return (
    <div className={cn("glass-card rounded-2xl p-5", hover && "glass-card-hover", className)}>
      {children}
    </div>
  );
}

type BadgeTone = "sky" | "violet" | "emerald" | "amber" | "rose" | "slate";

const TONE_CLASSES: Record<BadgeTone, string> = {
  sky: "bg-[#38BDF8]/15 text-[#38BDF8] border-[#38BDF8]/30",
  violet: "bg-[#8B5CF6]/15 text-[#A78BFA] border-[#8B5CF6]/30",
  emerald: "bg-[#22C55E]/15 text-[#22C55E] border-[#22C55E]/30",
  amber: "bg-[#F59E0B]/15 text-[#F59E0B] border-[#F59E0B]/30",
  rose: "bg-[#EF4444]/15 text-[#EF4444] border-[#EF4444]/30",
  slate: "bg-slate-700/40 text-[#94A3B8] border-slate-600/40",
};

export function Badge({
  children,
  tone = "slate",
  className,
}: {
  children: React.ReactNode;
  tone?: BadgeTone;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide",
        TONE_CLASSES[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Button({
  children,
  variant = "primary",
  size = "md",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "success";
  size?: "sm" | "md" | "lg";
}) {
  const variants = {
    primary:
      "bg-[#38BDF8] text-[#080D18] font-semibold hover:bg-[#56CCF9] shadow-[0_0_20px_-5px_rgba(56,189,248,0.5)]",
    secondary:
      "bg-[#1E293B]/90 text-[#F8FAFC] border border-slate-700/70 hover:border-[#38BDF8]/50 hover:bg-[#26354D]",
    ghost: "text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-slate-800/50",
    danger: "bg-[#EF4444]/15 text-[#EF4444] border border-[#EF4444]/40 hover:bg-[#EF4444]/25",
    success: "bg-[#22C55E] text-[#080D18] font-semibold hover:bg-[#34D36E]",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs rounded-lg",
    md: "px-4 py-2 text-sm rounded-xl",
    lg: "px-5 py-2.5 text-sm rounded-xl",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 transition-all duration-150 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function SectionHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between mb-6">
      <div>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-[#F8FAFC]">
          {title}
        </h1>
        {subtitle && <p className="mt-1 text-sm text-[#94A3B8]">{subtitle}</p>}
      </div>
      {action && <div className="flex flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(function Input({ className, ...props }, ref) {
  return (
    <input
      ref={ref}
      className={cn(
        "w-full rounded-xl border border-slate-700/70 bg-[#0B1220]/90 px-3.5 py-2 text-sm text-[#F8FAFC] placeholder:text-slate-500 focus:border-[#38BDF8] focus:outline-none focus:ring-1 focus:ring-[#38BDF8]/40",
        className
      )}
      {...props}
    />
  );
});

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(function Select({ className, children, ...props }, ref) {
  return (
    <select
      ref={ref}
      className={cn(
        "w-full rounded-xl border border-slate-700/70 bg-[#0B1220]/90 px-3.5 py-2 text-sm text-[#F8FAFC] focus:border-[#38BDF8] focus:outline-none focus:ring-1 focus:ring-[#38BDF8]/40",
        className
      )}
      {...props}
    >
      {children}
    </select>
  );
});

