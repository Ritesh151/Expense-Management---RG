import { Tag } from "lucide-react";
import { Badge, type BadgeVariant } from "@/components/ui/badge";

export interface CategoryBadgeProps {
  label: string;
  tone?: BadgeVariant;
  className?: string;
}

export function CategoryBadge({
  label,
  tone = "neutral",
  className,
}: CategoryBadgeProps) {
  return (
    <Badge variant={tone} className={className}>
      <Tag className="h-3 w-3" aria-hidden="true" />
      <span>{label}</span>
    </Badge>
  );
}
