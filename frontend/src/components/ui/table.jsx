import { cn } from "../../lib/utils";

export function Table({ className, ...props }) {
  return <table className={cn("w-full text-sm", className)} {...props} />;
}

export function THead({ className, ...props }) {
  return <thead className={cn("bg-indigo-50 text-igdtuw-primary", className)} {...props} />;
}

export function TBody({ className, ...props }) {
  return <tbody className={cn("divide-y divide-indigo-100", className)} {...props} />;
}
