// ClauseDiff：新舊版條文字詞差異並排對照，左卡以刪除線標示舊文移除處，右卡以綠底標示新文新增處。
import { useMemo } from "react";
import { InlineCitationGroup } from "@/components/ai/inline-citation";
import type { SourcePassage } from "@/types/api";

export interface ClauseDiffProps {
  oldLabel: string;
  newLabel: string;
  oldText: string;
  newText: string;
  oldSources: number[];
  newSources: number[];
  allSources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer?: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
  rule?: string;
}

interface DiffSegment {
  type: "equal" | "del" | "ins";
  text: string;
}

const TOKEN_REGEX =
  /[A-Za-z0-9]+(?:[.,%-][A-Za-z0-9]+)*|[\u4e00-\u9fff]|\s+|[^\sA-Za-z0-9\u4e00-\u9fff]/g;

function tokenize(input: string): string[] {
  return input.match(TOKEN_REGEX) ?? [];
}

function mergeSegments(segments: DiffSegment[]): DiffSegment[] {
  const merged: DiffSegment[] = [];
  for (const seg of segments) {
    if (!seg.text) continue;
    const prev = merged[merged.length - 1];
    if (prev && prev.type === seg.type) {
      prev.text += seg.text;
    } else {
      merged.push({ ...seg });
    }
  }
  return merged;
}

function computeTokenDiff(oldText: string, newText: string): DiffSegment[] {
  if (!oldText && !newText) return [];
  if (!oldText) return [{ type: "ins", text: newText }];
  if (!newText) return [{ type: "del", text: oldText }];
  if (oldText === newText) return [{ type: "equal", text: oldText }];

  const a = tokenize(oldText);
  const b = tokenize(newText);

  // 先切掉前後完全相同的區段，縮小動態規劃表格大小
  let prefixLen = 0;
  while (
    prefixLen < a.length &&
    prefixLen < b.length &&
    a[prefixLen] === b[prefixLen]
  ) {
    prefixLen++;
  }

  let suffixLen = 0;
  while (
    suffixLen < a.length - prefixLen &&
    suffixLen < b.length - prefixLen &&
    a[a.length - 1 - suffixLen] === b[b.length - 1 - suffixLen]
  ) {
    suffixLen++;
  }

  const prefixText = a.slice(0, prefixLen).join("");
  const suffixText = suffixLen > 0 ? a.slice(a.length - suffixLen).join("") : "";

  const midA = a.slice(prefixLen, a.length - suffixLen);
  const midB = b.slice(prefixLen, b.length - suffixLen);

  const out: DiffSegment[] = [];
  if (prefixText) out.push({ type: "equal", text: prefixText });

  if (midA.length === 0 && midB.length === 0) {
    // 僅有共同前後綴
  } else if (midA.length * midB.length > 90000) {
    // 超長段落直接整段對照，避免畫面計算卡頓
    if (midA.length > 0) out.push({ type: "del", text: midA.join("") });
    if (midB.length > 0) out.push({ type: "ins", text: midB.join("") });
  } else {
    const m = midA.length;
    const n = midB.length;
    const dp: Uint16Array[] = Array.from(
      { length: m + 1 },
      () => new Uint16Array(n + 1)
    );
    for (let i = m - 1; i >= 0; i--) {
      for (let j = n - 1; j >= 0; j--) {
        if (midA[i] === midB[j]) {
          dp[i][j] = dp[i + 1][j + 1] + 1;
        } else {
          dp[i][j] =
            dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1];
        }
      }
    }

    let i = 0;
    let j = 0;
    while (i < m && j < n) {
      if (midA[i] === midB[j]) {
        out.push({ type: "equal", text: midA[i] });
        i++;
        j++;
      } else if (dp[i + 1][j] >= dp[i][j + 1]) {
        out.push({ type: "del", text: midA[i] });
        i++;
      } else {
        out.push({ type: "ins", text: midB[j] });
        j++;
      }
    }
    while (i < m) {
      out.push({ type: "del", text: midA[i++] });
    }
    while (j < n) {
      out.push({ type: "ins", text: midB[j++] });
    }
  }

  if (suffixText) out.push({ type: "equal", text: suffixText });
  return mergeSegments(out);
}

export function ClauseDiff({
  oldLabel,
  newLabel,
  oldText,
  newText,
  oldSources,
  newSources,
  allSources,
  activeSourceN,
  onSelectSource,
  onOpenDocViewer,
  rule,
}: ClauseDiffProps) {
  const segments = useMemo(
    () => computeTokenDiff(oldText, newText),
    [oldText, newText]
  );

  const keyedSegments = useMemo(() => {
    let offset = 0;
    return segments.map((seg) => {
      const key = `${seg.type}-${offset}`;
      offset += seg.text.length;
      return { ...seg, key };
    });
  }, [segments]);

  return (
    <div className="rounded-lg border border-border bg-card p-3 space-y-2.5">
      <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
        {/* 舊版條文卡 */}
        <div className="rounded-md border border-rose-200/80 bg-rose-50/40 p-2.5 dark:border-rose-900/50 dark:bg-rose-950/20">
          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-1 text-xs font-medium text-rose-900 dark:text-rose-200">
            <span>{oldLabel}</span>
            {oldSources.length > 0 && (
              <InlineCitationGroup
                sourceNumbers={oldSources}
                allSources={allSources}
                activeSourceN={activeSourceN}
                onSelectSource={onSelectSource}
                onOpenDocViewer={onOpenDocViewer}
              />
            )}
          </div>
          <p className="text-[14px] leading-[1.65] text-foreground whitespace-pre-wrap tabular-nums">
            {!oldText ? (
              <span className="italic text-muted-foreground">
                （沒有這項規定）
              </span>
            ) : (
              keyedSegments.map((seg) => {
                if (seg.type === "ins") return null;
                if (seg.type === "del") {
                  return (
                    <del
                      key={seg.key}
                      className="rounded bg-rose-200/80 px-0.5 text-rose-950 line-through decoration-rose-700 dark:bg-rose-900/60 dark:text-rose-100"
                    >
                      {seg.text}
                    </del>
                  );
                }
                return (
                  <span key={seg.key} className="text-muted-foreground">
                    {seg.text}
                  </span>
                );
              })
            )}
          </p>
        </div>

        {/* 現行有效條文卡 */}
        <div className="rounded-md border border-emerald-200/90 bg-emerald-50/50 p-2.5 dark:border-emerald-900/50 dark:bg-emerald-950/20">
          <div className="mb-1.5 flex flex-wrap items-center justify-between gap-1 text-xs font-medium text-emerald-900 dark:text-emerald-200">
            <span>{newLabel}</span>
            {newSources.length > 0 && (
              <InlineCitationGroup
                sourceNumbers={newSources}
                allSources={allSources}
                activeSourceN={activeSourceN}
                onSelectSource={onSelectSource}
                onOpenDocViewer={onOpenDocViewer}
              />
            )}
          </div>
          <p className="text-[14px] leading-[1.65] text-foreground whitespace-pre-wrap tabular-nums">
            {!newText ? (
              <span className="italic text-muted-foreground">（已刪除）</span>
            ) : (
              keyedSegments.map((seg) => {
                if (seg.type === "del") return null;
                if (seg.type === "ins") {
                  return (
                    <ins
                      key={seg.key}
                      className="rounded bg-emerald-200/85 px-0.5 font-semibold text-emerald-950 no-underline dark:bg-emerald-900/60 dark:text-emerald-100"
                    >
                      {seg.text}
                    </ins>
                  );
                }
                return <span key={seg.key}>{seg.text}</span>;
              })
            )}
          </p>
        </div>
      </div>

      {rule && (
        <p className="text-xs text-muted-foreground">
          判斷依據：{rule}
        </p>
      )}
    </div>
  );
}
