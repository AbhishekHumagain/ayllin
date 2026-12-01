import type { ReactNode } from "react";
import { CircleHelp } from "lucide-react";
import { safeLink } from "../api";
export function External({
  href,
  children,
  className = "",
}: {
  href?: string;
  children: ReactNode;
  className?: string;
}) {
  const url = safeLink(href);
  return url ? (
    <a
      href={url}
      className={className}
      target={url.startsWith(window.location.origin) ? undefined : "_blank"}
      rel="noreferrer"
    >
      {children}
    </a>
  ) : (
    <span className={className}>{children}</span>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <CircleHelp size={20} />
      <p>{children}</p>
    </div>
  );
}
export function Label({ children }: { children: ReactNode }) {
  return <span className="eyebrow">{children}</span>;
}
