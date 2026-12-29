// 回答下方的追問建議。
// 注意：以下題目是針對範例知識庫（企業規章）寫的展示用預設值，
// 換成其他領域的知識庫時請改寫這些句子。
import type { AskResult } from "@/types/api";

export const DEMO_FOLLOW_UPS = {
  version: {
    withTitle: (title: string) =>
      `請說明《${title}》除了這次變更外還有哪些適用條件？`,
    withoutTitle: "這項規定的適用對象與申請流程是什麼？",
    others: [
      "這次調整的生效日期與過渡期規定為何？",
      "若在公告日前已發生的案件該適用舊版還是新版？",
    ],
  },
  conflict: {
    others: [
      "這兩份文件的發文文號與生效或公告日期分別是什麼？",
      "知識庫中還有其他相關補充公告或會議紀錄嗎？",
    ],
  },
  insufficient: {
    withTitle: (title: string) => `《${title}》實際有規定哪些相關標準？`,
    withoutTitle: "知識庫裡目前有哪些相關類別的文件？",
    others: ["如果要補充這項規定，建議提供哪類文件？"],
  },
  grounded: {
    withTitle: (title: string) => `請整理《${title}》的申請資格與注意事項`,
    withoutTitle: "這項規定有例外條款或上限限制嗎？",
    others: ["有相關的表單、佐證文件或核簽層級要求嗎？"],
  },
} as const;

/** 依回答狀態與第一個引用文件標題，組出 2～3 個追問建議 */
export function buildContextualFollowUps(result: AskResult): string[] {
  const firstTitle = result.sources[0]?.title;
  switch (result.status) {
    case "version": {
      const cfg = DEMO_FOLLOW_UPS.version;
      const target = result.changes[0]?.title || firstTitle;
      return [
        target ? cfg.withTitle(target) : cfg.withoutTitle,
        ...cfg.others,
      ];
    }
    case "conflict":
      return [...DEMO_FOLLOW_UPS.conflict.others];
    case "insufficient":
    case "grounded": {
      const cfg = DEMO_FOLLOW_UPS[result.status];
      return [
        firstTitle ? cfg.withTitle(firstTitle) : cfg.withoutTitle,
        ...cfg.others,
      ];
    }
  }
}
