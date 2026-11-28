import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function PageHeader({ title, description, action }: PageHeaderProps) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">{title}</h1>
        <p className="mt-1 text-sm text-[#43574c]">{description}</p>
      </div>
      {action}
    </div>
  );
}
