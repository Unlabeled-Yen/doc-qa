// 文件清單的共用工具：補齊後端舊資料缺少的欄位、取副檔名、判斷是否為 Wiki 彙整頁。
import type { DocCategory, DocumentItem } from "@/types/api";

// 初次載入與任何異動後重新整理都必須用同一個網址，否則 Wiki 文件會從左欄消失
export const DOCUMENTS_LIST_URL = "/api/documents?include_wiki=true";

export function normalizeDocument(raw: DocumentItem): DocumentItem {
  const hasDate =
    raw.has_date ?? Boolean(raw.effective_date || raw.announce_date);
  let category: DocCategory | undefined = raw.category;
  if (!category) {
    if (raw.status === "void") category = "void";
    else if (raw.status === "draft") category = "draft";
    else category = "active";
  }
  return {
    ...raw,
    has_date: hasDate,
    category,
    family_key: raw.family_key ?? raw.title,
    has_raw_file: raw.has_raw_file ?? false,
    relations: raw.relations ?? [],
    tags: raw.tags ?? [],
    notes: raw.notes ?? [],
  };
}

export function getDocExtension(filename: string): string {
  const dot = filename.lastIndexOf(".");
  return dot >= 0 ? filename.slice(dot).toLowerCase() : "";
}

// Wiki 彙整頁以負數 id 表示，或後端直接標記 category = "wiki"
export function isWikiDocument(doc: DocumentItem): boolean {
  return doc.category === "wiki" || doc.id < 0;
}

// 從 FastAPI 錯誤回應中取出可讀訊息；解析失敗時回傳 fallback
export async function readErrorDetail(
  res: Response,
  fallback: string
): Promise<string> {
  try {
    const body = (await res.json()) as {
      detail?: string | Array<{ msg?: string }>;
      message?: string;
    };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail[0]?.msg)
      return `格式錯誤：${body.detail[0].msg}`;
    if (body.message) return body.message;
  } catch {
    // 回應不是 JSON，沿用預設訊息
  }
  return fallback;
}
