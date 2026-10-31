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

export interface ChatResponse {
  reply: string;
  session_id: string;
  application_id?: string;
  certificate_type?: CertificateType;
  current_step?: WorkflowStep;
  pending_questions: string[];
  suggested_documents: string[];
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
}
