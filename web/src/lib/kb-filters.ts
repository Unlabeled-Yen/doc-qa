// 左欄文件庫的篩選、計數與排序（純函式，方便單獨測試）。
import type { DocumentItem } from "@/types/api";
import { getDocExtension, isWikiDocument } from "./documents";

export type KbStatusFilter =
  | "all"
  | "active"
  | "amended"
  | "inactive"
  | "no_date"
  | "wiki";

export type KbExtFilter = "all" | ".pdf" | ".md" | ".txt";

export type KbSortMode = "default" | "date_desc" | "family";

export interface KbFilterState {
  keyword: string;
  statusFilter: KbStatusFilter;
  extFilter: KbExtFilter;
  sortMode: KbSortMode;
  focusDocIds: number[] | null;
}

function docDate(doc: DocumentItem): string {
  return doc.effective_date || doc.announce_date || "";
}

function matchesStatus(
  doc: DocumentItem,
  filter: KbStatusFilter,
  hasKeyword: boolean
): boolean {
  const isWiki = isWikiDocument(doc);
  if (filter === "wiki") return isWiki;
  // Wiki 彙整頁平常不列出，只有輸入關鍵字搜尋時才一併顯示
  if (isWiki) return hasKeyword && filter === "all";
  if (filter === "all") return true;
  const cat = doc.category ?? "active";
  switch (filter) {
    case "active":
      return cat === "active";
    case "amended":
      return cat === "amended" || cat === "superseded";
    case "inactive":
      return cat === "void" || cat === "draft" || cat === "pending";
    case "no_date":
      return !doc.has_date;
  }
}

export function countByStatus(
  documents: DocumentItem[]
): Record<KbStatusFilter, number> {
  const counts: Record<KbStatusFilter, number> = {
    all: 0,
    active: 0,
    amended: 0,
    inactive: 0,
    no_date: 0,
    wiki: 0,
  };
  for (const doc of documents) {
    if (isWikiDocument(doc)) {
      counts.wiki++;
      continue;
    }
    const cat = doc.category ?? "active";
    counts.all++;
    if (cat === "active") counts.active++;
    else if (cat === "amended" || cat === "superseded") counts.amended++;
    else if (cat === "void" || cat === "draft" || cat === "pending")
      counts.inactive++;
    if (!doc.has_date) counts.no_date++;
  }
  return counts;
}

export function filterAndSortDocuments(
  documents: DocumentItem[],
  state: KbFilterState
): DocumentItem[] {
  const kw = state.keyword.trim().toLowerCase();
  const filtered = documents.filter((doc) => {
    if (state.focusDocIds && !state.focusDocIds.includes(doc.id)) return false;
    if (!matchesStatus(doc, state.statusFilter, Boolean(kw))) return false;
    if (
      state.extFilter !== "all" &&
      getDocExtension(doc.filename) !== state.extFilter
    )
      return false;
    if (kw) {
      const haystack = [doc.title, doc.filename, doc.doc_no, ...(doc.tags ?? [])]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      if (!haystack.includes(kw)) return false;
    }
    return true;
  });

  if (state.sortMode === "date_desc") {
    return [...filtered].sort((a, b) => {
      const da = docDate(a);
      const db = docDate(b);
      if (da === db) return b.id - a.id;
      return db.localeCompare(da);
    });
  }
  if (state.sortMode === "family") {
    return [...filtered].sort((a, b) => {
      const cmp = (a.family_key || a.title).localeCompare(
        b.family_key || b.title,
        "zh-Hant"
      );
      if (cmp !== 0) return cmp;
      return docDate(b).localeCompare(docDate(a));
    });
  }
  return filtered;
}
