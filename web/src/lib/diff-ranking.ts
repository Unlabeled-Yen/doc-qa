// 版本差異條目的排序與分組：把和本次提問最相關的條文變更排在前面，
// 其餘（未變更、只換措辭、或相關度低）收進「附帶對照」。
import type { AskResult, VersionChange, VersionChangeItem } from "@/types/api";

/** 條目中有變動的數字也出現在提問或回答裡，每個加這麼多分 */
export const CHANGED_NUMBER_IN_ANSWER_SCORE = 10;
/** 提問與條目共有的每個二字詞（bigram）加這麼多分 */
export const SHARED_QUESTION_BIGRAM_SCORE = 1;
/** 條目含數字但數字完全沒變（只是改措辭）時扣這麼多分 */
export const REWORD_ONLY_PENALTY = 6;
/** 只要有任一條目達到此分數，就視為「有明確命中」，開始把低分條目收起來 */
export const HIGH_SIGNAL_SCORE = 8;
/** 有明確命中時，達到此分數的條目才列為主要變更 */
export const SUBSTANTIVE_MIN_SCORE = 4;
/** 舊新文字完全相同的條目分數 */
const UNCHANGED_SCORE = -1;

export interface RankedChange {
  /** 由 change／item 在原始陣列中的位置組成，作為 React key */
  key: string;
  change: VersionChange;
  item: VersionChangeItem;
  score: number;
}

export interface RankedChanges {
  /** 與提問相關的實質變更，依分數由高到低 */
  substantive: RankedChange[];
  /** 未變更、只換措辭或相關度低的其餘條目 */
  secondary: RankedChange[];
}

function extractNumbers(s: string): Set<string> {
  const matches = s.replace(/,/g, "").match(/\d+(?:\.\d+)?/g) ?? [];
  return new Set(matches);
}

function extractBigrams(s: string): Set<string> {
  const clean = s.replace(/[^\u4e00-\u9fffA-Za-z0-9]/g, "");
  const out = new Set<string>();
  for (let i = 0; i < clean.length - 1; i++) {
    out.add(clean.slice(i, i + 2));
  }
  return out;
}

function symmetricDifference(a: Set<string>, b: Set<string>): Set<string> {
  const out = new Set<string>();
  for (const n of a) if (!b.has(n)) out.add(n);
  for (const n of b) if (!a.has(n)) out.add(n);
  return out;
}

/**
 * 為每個版本變更條目打分並分組。
 *
 * 分數 = 變動數字出現在問答中的次數 × CHANGED_NUMBER_IN_ANSWER_SCORE
 *      + 與提問共有的二字詞數 × SHARED_QUESTION_BIGRAM_SCORE
 *      − （只改措辭時）REWORD_ONLY_PENALTY
 *
 * 若沒有任何條目達到 HIGH_SIGNAL_SCORE，代表無法判斷哪條最相關，全部列為主要變更；
 * 否則只有分數 ≥ SUBSTANTIVE_MIN_SCORE 的條目列為主要變更。
 */
export function rankVersionChanges(result: AskResult): RankedChanges {
  const questionText = `${result.question} ${result.standalone_question}`;
  const answerText = `${questionText} ${result.sentences
    .map((s) => s.text)
    .join(" ")}`;
  const answerNums = extractNumbers(answerText);
  const questionBigrams = extractBigrams(questionText);

  const scored: RankedChange[] = [];
  const secondary: RankedChange[] = [];

  result.changes.forEach((change, changeIdx) => {
    change.items.forEach((item, itemIdx) => {
      const key = `${changeIdx}-${itemIdx}`;
      if (item.old.trim() === item.new.trim()) {
        secondary.push({ key, change, item, score: UNCHANGED_SCORE });
        return;
      }
      const oldNums = extractNumbers(item.old);
      const newNums = extractNumbers(item.new);
      const changedNums = symmetricDifference(oldNums, newNums);

      let score = 0;
      for (const n of changedNums) {
        if (answerNums.has(n)) score += CHANGED_NUMBER_IN_ANSWER_SCORE;
      }
      const itemBigrams = extractBigrams(`${item.old} ${item.new}`);
      for (const bg of questionBigrams) {
        if (itemBigrams.has(bg)) score += SHARED_QUESTION_BIGRAM_SCORE;
      }
      const rewordOnly = oldNums.size > 0 && changedNums.size === 0;
      if (rewordOnly) score -= REWORD_ONLY_PENALTY;

      scored.push({ key, change, item, score });
    });
  });

  scored.sort((a, b) => b.score - a.score);
  const hasHighSignal = scored.some((d) => d.score >= HIGH_SIGNAL_SCORE);
  const substantive: RankedChange[] = [];
  for (const d of scored) {
    if (!hasHighSignal || d.score >= SUBSTANTIVE_MIN_SCORE) {
      substantive.push(d);
    } else {
      secondary.push(d);
    }
  }
  return { substantive, secondary };
}
