import type { ReactNode } from "react";

type BannerVariant = "info" | "success" | "warning" | "error";

interface StatusBannerProps {
  variant: BannerVariant;
  children: ReactNode;
  className?: string;
}

const VARIANT_CLASSES: Record<BannerVariant, string> = {
  info: "border-[#d5dfd7] bg-[#e7f6f4] text-[#14452f]",
  success: "border-[#0d7a72]/30 bg-[#e7f6f4] text-[#095c56]",
  warning: "border-amber-300 bg-amber-50 text-amber-950",
  error: "border-rose-300 bg-rose-50 text-rose-950",
};

export function StatusBanner({ variant, children, className = "" }: StatusBannerProps) {
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`rounded-xl border p-3.5 text-xs ${VARIANT_CLASSES[variant]} ${className}`.trim()}
    >
      {children}
    </div>
  );
}
