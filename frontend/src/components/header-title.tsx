"use client";

import { usePathname } from "next/navigation";

import { TOOLS } from "@/lib/tools";

export function HeaderTitle() {
  const pathname = usePathname();
  const match = pathname?.match(/^\/tools\/([^/]+)/);
  const tool = match ? TOOLS.find((t) => t.slug === match[1]) : undefined;

  return (
    <div className="flex items-center gap-2 text-sm">
      <span className={tool ? "text-muted-foreground" : "font-medium"}>
        PDF Kit
      </span>
      {tool && (
        <>
          <span className="text-muted-foreground">/</span>
          <span className="font-medium">{tool.title}</span>
        </>
      )}
    </div>
  );
}
