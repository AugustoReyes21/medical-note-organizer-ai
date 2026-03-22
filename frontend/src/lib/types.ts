export type AnalysisStatus = "success" | "needs_review" | "error";

export type DocumentType =
  | "lab_result"
  | "academic_document"
  | "medical_document"
  | "support_document"
  | "other"
  | "unknown";

export interface ToolTraceItem {
  tool: string;
  reason: string;
  success: boolean;
}

export interface AnalysisResponse {
  status: AnalysisStatus;
  document_type: DocumentType;
  summary: string;
  extracted_data: Record<string, unknown>;
  warnings: string[];
  needs_clarification: boolean;
  clarifying_questions: string[];
  tool_trace: ToolTraceItem[];
}
