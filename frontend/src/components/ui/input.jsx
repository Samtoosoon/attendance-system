import { cn } from "../../lib/utils";

export function Input({ className, ...props }) {
  return (
    <input
      className={cn(
        "flex h-10 w-full rounded-xl border border-indigo-200 bg-white px-3 py-2 text-sm outline-none focus:border-igdtuw-secondary",
        className,
      )}
      {...props}
    />
  );
}
