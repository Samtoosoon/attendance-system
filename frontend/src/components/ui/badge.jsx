import { cn } from "../../lib/utils";

export function Badge({ className, present = false, ...props }) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2 py-1 text-xs font-semibold",
        present ? "bg-emerald-100 text-emerald-700" : "bg-rose-100 text-rose-700",
        className,
      )}
      {...props}
    />
  );
}
