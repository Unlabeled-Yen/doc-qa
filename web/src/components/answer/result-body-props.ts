// 各種回答內容區塊共用的 Props 型別。
import type { AskResult } from "@/types/api";

export type OpenDocViewer = (
  docId: number,
  page?: number | null,
  highlight?: string
) => void;

export interface ResultBodyProps {
  result: AskResult;
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer: OpenDocViewer;
}
