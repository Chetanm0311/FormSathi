export type Language = "en" | "hi" | "mr";

export type CertificateType = "INCOME_CERT" | "CASTE_CERT" | "NCL_CERT" | "UNKNOWN";

export type WorkflowStep =
  | "GREETING"
  | "SERVICE_IDENTIFIED"
  | "ELIGIBILITY_PENDING"
  | "ELIGIBILITY_ASSESSED"
  | "DOCUMENTS_PENDING"
  | "DOCUMENTS_UPLOADED"
  | "DOCUMENTS_VALIDATED"
  | "DRAFT_READY"
  | "AWAITING_APPROVAL"
  | "READY_FOR_PORTAL"
  | "COMPLETE";

export type ApplicationStatus =
  | "INITIATED"
  | "SERVICE_IDENTIFIED"
  | "ELIGIBILITY_PENDING"
  | "ELIGIBILITY_ASSESSED"
  | "DOCUMENTS_PENDING"
  | "DOCUMENTS_UPLOADED"
  | "DOCUMENTS_VALIDATED"
  | "DRAFT_READY"
  | "AWAITING_USER_APPROVAL"
  | "READY_FOR_OFFICIAL_PORTAL"
  | "SUBMISSION_SIMULATED"
  | "SUBMITTED_CONFIRMED"
  | "UNDER_REVIEW"
  | "APPROVED"
  | "REJECTED"
  | "CORRECTION_REQUIRED";

export type VerificationStatus =
  | "PENDING"
  | "VERIFIED"
  | "REJECTED"
  | "NEEDS_REVIEW";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: Date;
}

export type ChatStage =
  | "IDENTIFYING"
  | "COLLECTING"
  | "AWAITING_DOCUMENTS"
  | "READY_TO_SUBMIT"
  | "SUBMITTED"
  | "NOT_ELIGIBLE";

export interface CollectedField {
  key: string;
  label: string;
  value: string;
}

export interface ChecklistItem {
  requirement_type: string;
  document_name: string;
  status: "AVAILABLE" | "MISSING" | "NEEDS_REVIEW";
  options: string[];
  notes?: string | null;
}

export interface ChatDocument {
  document_id: string;
  document_type: string;
  filename: string;
  verification_status: string;
}

export interface SubmissionReceipt {
  application_id: string;
  external_application_id: string;
  portal: string;
  status: string;
  message: string;
  is_simulated: boolean;
}

/** A saved conversation: the usual snapshot plus its messages, for redrawing after a refresh. */
export interface ChatRestoreResponse extends ChatResponse {
  history: { role: "user" | "assistant"; content: string }[];
}

export interface ChatResponse {
  reply: string;
  session_id: string;
  application_id?: string | null;
  certificate_type?: CertificateType | null;
  current_step?: WorkflowStep | null;
  stage: ChatStage;
  collected: CollectedField[];
  checklist: ChecklistItem[];
  documents: ChatDocument[];
  can_upload: boolean;
  ready_to_submit: boolean;
  submission?: SubmissionReceipt | null;
}

export interface Document {
  id: string;
  document_type: string;
  original_filename: string;
  verification_status: VerificationStatus;
  extracted_data?: Record<string, unknown>;
  extraction_confidence?: number;
  uploaded_at: string;
  download_url?: string;
}

export interface Application {
  id: string;
  service_code: string;
  service_name: string;
  application_status: ApplicationStatus;
  application_data?: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface GovernmentService {
  service_code: string;
  service_name: string;
  department: string;
  time_limit_days?: number;
  designated_officer?: string;
}

export interface EligibilityResult {
  service_code: string;
  outcome: "POTENTIALLY_ELIGIBLE" | "NOT_ELIGIBLE" | "INSUFFICIENT_INFO";
  conditions: Array<{
    condition: string;
    satisfied: boolean;
    explanation: string;
  }>;
  explanation: string;
  missing_information: string[];
  evaluated_by: string;
}

export interface StatusHistoryItem {
  old_status?: string;
  new_status: string;
  source: string;
  notes?: string;
  timestamp: string;
}

export interface ApplicationStatus_Response {
  application_id: string;
  current_status: ApplicationStatus;
  is_simulated: boolean;
  history: StatusHistoryItem[];
  external_application_id?: string | null;
  portal?: string | null;
  submission_status?: string | null;
  submitted_at?: string | null;
  // Filled once an admin has decided
  reviewed_at?: string | null;
  review_notes?: string | null;
  certificate_number?: string | null;
}

// ── Admin ────────────────────────────────────────────────────────────────────

export type FindingStatus = "PASS" | "WARN" | "FAIL" | "INFO";
export type AiRecommendation = "APPROVE" | "REJECT" | "NEEDS_ATTENTION";
export type AdminQueueFilter = "pending" | "approved" | "rejected" | "all";

export interface AiFinding {
  check: string;
  status: FindingStatus;
  detail: string;
}

export interface AiReview {
  recommendation: AiRecommendation;
  summary: string;
  suggested_note: string;
  findings: AiFinding[];
  generated_at: string;
  used_llm: boolean;
}

export interface AdminApplicationSummary {
  id: string;
  service_code: string;
  service_name: string;
  applicant_name?: string | null;
  applicant_email?: string | null;
  application_status: ApplicationStatus;
  external_application_id?: string | null;
  submitted_at?: string | null;
  reviewed_at?: string | null;
  certificate_number?: string | null;
  ai_recommendation?: AiRecommendation | null;
}

export interface AdminDocument {
  document_id: string;
  document_type: string;
  filename: string;
  verification_status: string;
  download_url?: string | null;
}

export interface AdminApplicationDetail extends AdminApplicationSummary {
  form_fields: Record<string, unknown>;
  documents: AdminDocument[];
  history: StatusHistoryItem[];
  review_notes?: string | null;
  reviewed_by_name?: string | null;
  is_simulated: boolean;
  ai_review?: AiReview | null;
}

export interface AdminStats {
  pending: number;
  approved: number;
  rejected: number;
  total: number;
}

export interface TriageResult {
  reviewed: number;
  skipped: number;
}
