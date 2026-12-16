import { ChevronDown } from "lucide-react";
import type { ComponentProps } from "react";

export function SeletorComSeta({ className, ...props }: ComponentProps<"select">) {
  return <span className={className ? "seletor-com-seta " + className : "seletor-com-seta"}>
    <select className="input" {...props} />
    <ChevronDown size={16} aria-hidden="true" />
  </span>;
}
