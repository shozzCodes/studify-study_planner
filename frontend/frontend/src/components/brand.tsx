import { cn } from "@/lib/utils";

export const APP_NAME = "Studify";
export const TAGLINE = "Study smarter. Stay organized.";
export const DEFAULT_TITLE = `${APP_NAME} – ${TAGLINE}`;

/** The Studify mark: a friendly "S" with a small spark. Colours follow the theme. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-7 shrink-0", className)} aria-hidden focusable="false">
      <rect width="32" height="32" rx="9" className="fill-primary" />
      <path
        d="M20.8 12.2c-.7-1.7-2.5-2.7-4.8-2.7-2.8 0-4.7 1.4-4.7 3.4 0 4.9 9.6 2.4 9.6 7.6 0 2.2-2 3.6-4.9 3.6-2.5 0-4.4-1.1-5.1-3"
        fill="none"
        className="stroke-primary-foreground"
        strokeWidth="2.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="24.2" cy="7.8" r="2.1" fill="#ffc53d" />
    </svg>
  );
}

/** Mark plus wordmark, used in the sidebar and the mobile header. */
export function Brand({ className }: { className?: string }) {
  return (
    <div className={cn("flex items-center gap-2.5 px-2", className)}>
      <LogoMark />
      <span className="text-[17px] font-semibold tracking-tight">{APP_NAME}</span>
    </div>
  );
}
