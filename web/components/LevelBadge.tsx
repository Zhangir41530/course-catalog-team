import { Badge } from "@/components/ui/badge";
import { LEVEL_LABEL, type Level } from "@/lib/types";

const DOTS: Record<Level, number> = { beginner: 1, intermediate: 2, advanced: 3 };

export function LevelBadge({ level }: { level: Level }) {
  return (
    <Badge variant="primary">
      <span aria-hidden className="flex gap-0.5">
        {[1, 2, 3].map((i) => (
          <span key={i} className={i <= DOTS[level] ? "size-1.5 rounded-full bg-primary" : "size-1.5 rounded-full bg-primary/25"} />
        ))}
      </span>
      {LEVEL_LABEL[level]}
    </Badge>
  );
}
