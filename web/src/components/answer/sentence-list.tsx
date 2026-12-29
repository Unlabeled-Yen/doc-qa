// SentenceList：逐句呈現回答，每句附引用膠囊；沒有來源或數值核對未命中的句子會加上黃色警示。
import { AlertTriangle } from "lucide-react";
import { cn } from "@/lib/utils";
import { InlineCitationGroup } from "@/components/ai/inline-citation";
import type { AnswerSentence, SourcePassage } from "@/types/api";
import type { OpenDocViewer } from "./result-body-props";

interface SentenceListProps {
  sentences: AnswerSentence[];
  allSources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: OpenDocViewer;
}

export function SentenceList({
  sentences,
  allSources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
}: SentenceListProps) {
  return (
    <div className="space-y-2.5 text-[16px] leading-[1.68] text-foreground tabular-nums">
      {sentences.map((s, idx) => {
        // 需提醒使用者：沒有引用來源，或句中數值／日期在來源中找不到
        const needsWarning = s.uncited || s.unsupported.length > 0;
        const isHighlightedBySource =
          activeSourceN !== null && s.sources.includes(activeSourceN);

        return (
          <div
            // 句子沒有後端 id，且同一份回答內順序固定，以位置加內容作為 key
            key={`${idx}-${s.text}`}
            className={cn(
              "rounded-md transition-colors",
              isHighlightedBySource &&
                "bg-primary/10 px-2 py-1 -mx-2 ring-1 ring-primary/40",
              needsWarning &&
                !isHighlightedBySource &&
                "border-l-2 border-amber-500 bg-amber-50/70 px-2.5 py-1.5 dark:bg-amber-950/30"
            )}
          >
            <p className="inline font-medium">
              <span>{s.text}</span>
              {s.sources.length > 0 && (
                <span className="ml-1 inline-flex align-baseline">
                  <InlineCitationGroup
                    sourceNumbers={s.sources}
                    allSources={allSources}
                    activeSourceN={activeSourceN}
                    onSelectSource={onSelectSource}
                    onOpenDocViewer={onOpenDocViewer}
                  />
                </span>
              )}
            </p>
            {needsWarning && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-amber-900 dark:text-amber-200">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                {s.uncited && <span>無來源依據，請勿直接採用</span>}
                {s.unsupported.length > 0 && (
                  <span>數值／日期核對未命中來源：{s.unsupported.join("、")}</span>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
