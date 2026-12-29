import type React from "react";

// ==========================================
// 1. 後端 API 回應與請求型別（/api/*）
// ==========================================

// 回答的四種判定狀態：有依據／版本差異／內容矛盾／資料不足
export type AnswerStatus = "grounded" | "version" | "conflict" | "insufficient";

export interface StarterQuestion {
  category: AnswerStatus;
  badge: string;
  question: string;
  hint: string;
}

// 後端支援的 LLM 驅動：本機 Ollama 或 OpenAI 相容服務
export type LlmProvider = "ollama" | "openai";

export interface KbInfo {
  kb: string;
  name: string;
  model: string;
  embed_model?: string;
  provider?: LlmProvider;
  doc_count?: number;
  wiki_count?: number;
  active_chunk_count?: number;
  starters?: StarterQuestion[];
}

export interface HealthStatus {
  ok: boolean;
  provider: LlmProvider;
  service_reachable: boolean;
  llm_model: string;
  llm_ready: boolean;
  embed_model: string;
  embed_ready: boolean;
  message: string;
}

export interface ModelOption {
  name: string;
  size_gb: number;
  is_embed: boolean;
  active: boolean;
}

export interface ModelsResponse {
  current: string;
  provider: LlmProvider;
  models: ModelOption[];
}

export type DocCategory =
  | "active"
  | "amended"
  | "superseded"
  | "void"
  | "draft"
  | "pending"
  | "wiki";

export type DocRelationKind =
  | "superseded_by"
  | "supersedes"
  | "revoked_by"
  | "revokes"
  | "amends"
  | "corrects"
  | "amended_by";

export interface DocRelation {
  kind: DocRelationKind;
  doc_id: number;
  title: string;
  filename: string;
}

export interface DocumentItem {
  id: number;
  filename: string;
  sha256?: string;
  title: string;
  version: string;
  effective_date: string;
  announce_date: string;
  doc_no: string;
  status: string; // "" | "void" | "draft"
  notes: string[];
  created?: string;
  chunk_count: number;
  tags: string[];
  category?: DocCategory;
  has_date?: boolean;
  family_key?: string;
  has_raw_file?: boolean;
  relations?: DocRelation[];
}

export interface DocChunk {
  id: number;
  seq: number;
  heading: string;
  clause: number | null;
  page: number | null;
  page_end: number | null;
  text: string;
}

export interface DocumentDetail extends DocumentItem {
  chunks: DocChunk[];
}

export interface UploadResult {
  status: "added" | "duplicate" | "error";
  filename: string;
  doc_id?: number | null;
  message: string;
  doc?: DocumentItem;
}

export interface MetaPatch {
  title?: string;
  version?: string;
  effective_date?: string;
  announce_date?: string;
  status?: "" | "void" | "draft";
}

export type AskStage = "search" | "version" | "write" | "check";

export interface AnswerSentence {
  text: string;
  sources: number[];
  uncited: boolean;
  unsupported: string[];
}

export interface SourceRank {
  rrf: number;
  vector_rank: number;
  vector_score: number;
  bm25_rank: number | null;
  bm25_score: number;
  rerank_score?: number | null;
  rerank_rank?: number | null;
}

export type SourceRole =
  | "retrieved"
  | "amendment"
  | "old_version"
  | "conflict"
  | "second_hop"
  | "wiki";

export interface SourcePassage {
  n: number;
  index: number;
  doc_id: number;
  filename: string;
  title: string;
  date: string;
  heading: string;
  page: number | null;
  page_end: number | null;
  text: string;
  context: string;
  role: SourceRole;
  wiki_type?: string;
  backing_sources?: string[];
  rank: SourceRank | null;
  note: string;
  marks: string[];
}

export interface VersionChangeItem {
  old: string;
  new: string;
}

export interface VersionChange {
  kind: "amendment" | "version";
  rule: string;
  rule_event?: string;
  title: string;
  old_label: string;
  new_label: string;
  old_sources: number[];
  new_sources: number[];
  items: VersionChangeItem[];
}

export interface ConflictSide {
  source: number;
  context: string;
  text: string;
}

export interface TimelineItem {
  date: string;
  title: string;
  filename: string;
  event: string;
  status: string;
}

export interface TraceInfo {
  query: string;
  documents: number;
  chunks: number;
  route?: string;
  route_mode?: string;
  rerank?: string;
  sent_to_model: number[];
  checks: string[];
  rules: string[];
}

export interface CalculationInput {
  name: string;
  value: number;
  from: "question" | "source";
}

export interface CalculationItem {
  label: string;
  expression: string;
  result: number;
  formatted: string;
  unit: string;
  source_n: number;
  source_title: string;
  basis_quote: string;
  inputs: CalculationInput[];
  verified: boolean;
}

export interface AskResult {
  question: string;
  standalone_question: string;
  status: AnswerStatus;
  label: string;
  sentences: AnswerSentence[];
  sources: SourcePassage[];
  changes: VersionChange[];
  notes: string[];
  conflicts: [ConflictSide, ConflictSide][];
  calculations?: CalculationItem[];
  missing: string;
  searched: string[];
  timeline: TimelineItem[];
  top_score?: number;
  timing: Record<string, number>;
  tokens: { input: number; output: number };
  trace: TraceInfo;
}

export type AskStreamEvent =
  | { type: "progress"; stage: AskStage; message: string }
  | { type: "result"; result: AskResult }
  | { type: "error"; message: string };

// ==========================================
// 2. 共用元件的 Props 型別
// ==========================================

export interface SidebarShellProps {
  leftOpen: boolean;
  onLeftOpenChange: (open: boolean) => void;
  rightOpen: boolean;
  onRightOpenChange: (open: boolean) => void;
  leftTitle?: string;
  rightTitle?: string;
  leftDrawerContent: React.ReactNode;
  rightDrawerContent: React.ReactNode;
  children: React.ReactNode;
}

export interface ResizableWorkspaceProps {
  leftCollapsed: boolean;
  rightCollapsed: boolean;
  leftPanel: React.ReactNode;
  centerPanel: React.ReactNode;
  rightPanel: React.ReactNode;
}

export interface VersionTimelineProps {
  items: TimelineItem[];
  onSelectDocument?: (filename: string) => void;
}

export interface PromptSuggestionProps {
  starters?: StarterQuestion[];
  followUps?: string[];
  onSelect: (question: string, asNewTopic?: boolean) => void;
  disabled?: boolean;
  variant?: "gallery" | "pills";
}

export interface PromptInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  disabled?: boolean;
  placeholder?: string;
  maxLength?: number;
  footer?: React.ReactNode;
}

export interface ComposerBarProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onResetConversation: () => void;
  onTriggerUpload?: () => void;
  history: string[];
  onRemoveHistoryItem: (index: number) => void;
  followUpMode: boolean;
  onFollowUpModeChange: (followUp: boolean) => void;
  isAsking: boolean;
  disabled?: boolean;
}

export interface SearchProgressProps {
  currentStage: AskStage | null;
  stageMessage?: string;
  elapsedSeconds: number;
  docCount?: number;
  chunkCount?: number;
}

export interface TraceInspectorProps {
  trace: TraceInfo;
  sources: SourcePassage[];
  timing: Record<string, number>;
  tokens: { input: number; output: number };
  topScore?: number;
  onFocusSource?: (n: number) => void;
  defaultOpen?: boolean;
}

export interface InlineCitationGroupProps {
  sourceNumbers: number[];
  allSources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer?: (docId: number, page?: number | null, highlight?: string) => void;
}

export interface SourcesSummaryProps {
  sources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenRightDrawer?: () => void;
}

export interface CalculatorCardProps {
  calculations: CalculationItem[];
  allSources: SourcePassage[];
  activeSourceN: number | null;
  onSelectSource: (n: number) => void;
  onOpenDocViewer?: (
    docId: number,
    page?: number | null,
    highlight?: string
  ) => void;
}
