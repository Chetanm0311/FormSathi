# FORMSATHI – REVENUE SERVICES EDITION
## Product Idea, Requirements & Technical Architecture Document

**Project Name:** FormSathi  
**Product:** AI-Powered Government Certificate Application Assistant  
**Hackathon:** Kiroween  
**Primary Category:** Frankenstein  
**Initial Geography:** Maharashtra, India  
**Initial Government Portal:** Aaple Sarkar  
**Initial Department:** Revenue Department  
**Document Version:** 1.0

---

# 1. PROJECT VISION

Build an AI-powered assistant that simplifies applying for Maharashtra government certificates.

Citizens often struggle with government application processes because they:

- Do not know which certificate to apply for.
- Do not understand eligibility criteria.
- Do not know which documents are required.
- Have difficulty understanding official application fields.
- Need to repeatedly enter personal information.
- Do not know how to correct incomplete applications.
- Have difficulty navigating government portals.
- Are unaware of dependencies between certificates.

FormSathi acts as an intelligent assistant between citizens and government service portals.

It understands the user's requirement, identifies the appropriate service, explains eligibility, prepares a document checklist, extracts information from uploaded documents, validates application data and prepares a structured application draft.

The user remains in control of the final application.

**Core vision: Make government certificate applications as simple as having a conversation with an assistant.**

---

# 2. REFERENCE GOVERNMENT PORTAL

The initial reference portal is:

Aaple Sarkar:
https://aaplesarkar.mahaonline.gov.in/

The initial department is Revenue Department.

Services visible in the Revenue Department include:

1. Income Certificate
2. Caste Certificate
3. Non-Creamy Layer Certificate
4. Age, Nationality and Domicile Certificate
5. EWS Certificate
6. Residence Certificate
7. Agriculturist Certificate
8. Senior Citizen Certificate
9. 7/12 Extract
10. Small Land Holder Certificate
11. Landless Labour Certificate
12. General Affidavit

The platform must use official government guidelines and application requirements as its source of truth.

Do not assume every service has the same eligibility conditions, required documents, processing time or application procedure.

---

# 3. PRODUCT STRATEGY

## 3.1 Initial MVP

Start with three services:

### Service A: Income Certificate

The assistant should help citizens:

- Understand the purpose of an income certificate.
- Identify eligibility and applicable requirements.
- Understand which income-related documents are required.
- Upload available documents.
- Extract relevant information.
- Identify missing or inconsistent details.
- Prepare an application draft.

### Service B: Caste Certificate

The assistant should help citizens:

- Understand the caste certificate application process.
- Identify applicable document requirements.
- Extract information from supporting documents.
- Identify missing documents.
- Explain the relevant application fields.
- Prepare an application draft.

### Service C: Non-Creamy Layer Certificate

The assistant should help citizens:

- Understand the NCL certificate application process.
- Identify applicable eligibility conditions.
- Understand income and supporting document requirements.
- Reuse verified information from previously uploaded documents.
- Identify missing or inconsistent information.
- Prepare an application draft.

Important: NCL eligibility must be evaluated using applicable official rules. Income alone must not be treated as sufficient to establish eligibility.

## 3.2 Future Services

After the MVP, extend the same platform to:

- Domicile Certificate.
- EWS Certificate.
- Residence Certificate.
- Senior Citizen Certificate.
- Agriculturist Certificate.
- Small Land Holder Certificate.
- 7/12 Extract.
- Other Revenue Department services.

Later, add Education Department scholarships and freeship applications using the same core architecture.

---

# 4. USER PERSONAS

### Persona 1: Student

Needs caste, income, NCL or domicile certificates for education-related purposes.

### Persona 2: Parent

Needs income or caste-related certificates for family members.

### Persona 3: General Citizen

Needs a government certificate but does not understand the application procedure.

### Persona 4: Assisted Service Operator

Helps citizens prepare applications and documents at a service centre.

The interface should support users who are not technically experienced.

---

# 5. PRIMARY USER JOURNEY

The primary experience must be conversational.

Example:

User:

"I need a Non-Creamy Layer certificate."

FormSathi:

"I can help you prepare the application. First, let's understand why you need it and which information is relevant."

The assistant then:

1. Identifies the requested certificate.
2. Explains the service in simple language.
3. Retrieves official eligibility and document requirements.
4. Asks for only the necessary missing information.
5. Generates a personalized document checklist.
6. Allows the user to upload available documents.
7. Extracts structured information using OCR.
8. Validates information and identifies inconsistencies.
9. Explains missing documents and possible next steps.
10. Generates an application draft.
11. Displays a complete review screen.
12. Guides the user to the official Aaple Sarkar portal.
13. Tracks application progress when supported by an authorized integration or user-provided status.

The assistant must not ask the user to upload every possible document before understanding the selected service.

---

# 6. FUNCTIONAL REQUIREMENTS

## FR-01: Conversational Service Discovery

The system must understand natural-language requests such as:

- "Mujhe income certificate banana hai."
- "I need a caste certificate."
- "I want an NCL certificate for college admission."
- "Which certificate do I need for my scholarship?"
- "How do I apply for a domicile certificate?"

The assistant must identify the relevant government service and explain its purpose.

It should ask clarifying questions when the requested service is ambiguous.

## FR-02: Government Service Knowledge Base

Maintain a structured knowledge base containing:

- Service name.
- Department.
- Official portal URL.
- Eligibility conditions.
- Required documents.
- Application instructions.
- Relevant government resolutions.
- Processing timelines, when officially specified.
- Fees, when officially specified.
- Applicable jurisdiction.
- Source publication date.
- Last verification date.

Use official government sources as the primary authority.

## FR-03: Eligibility Agent

The Eligibility Agent must:

- Retrieve applicable official eligibility conditions.
- Compare user-provided information with those conditions.
- Identify satisfied conditions.
- Identify unsatisfied conditions.
- Identify missing information.
- Explain the reasoning in simple language.

Eligibility outcomes:

- Potentially eligible.
- Not eligible based on supplied information.
- Insufficient information.

Use deterministic rule evaluation for conditions that can be expressed as explicit rules.

Do not allow an LLM to invent eligibility criteria.

## FR-04: Document Intelligence Agent

Support uploads in:

- PDF
- JPG
- JPEG
- PNG

The system should:

- Detect document type.
- Extract text using OCR.
- Extract relevant structured fields.
- Detect unreadable documents.
- Identify dates and document numbers where available.
- Return extraction confidence.
- Ask the user to verify extracted information.

Example document types:

- Income proof.
- Caste certificate.
- Ration card.
- School leaving certificate.
- Residence proof.
- Identity proof.
- Land records.
- Affidavits.
- Other officially required supporting documents.

The actual supported document checklist must be service-specific and based on verified official instructions.

## FR-05: Document Dependency Engine

This is one of the most important features.

The system must understand dependencies between certificates and services.

Example:

A user requests an NCL certificate.

The assistant identifies:

- Which supporting certificates are required.
- Whether the user already has those documents.
- Whether any additional income or family information is required.
- Whether an existing document is expired or unreadable.
- Which application should be completed first, if there is an actual prerequisite.

The system must not assume that every document used in one service is automatically required in another.

Represent dependencies as configurable, versioned rules rather than hardcoding them in agent prompts.

## FR-06: Document Validation Agent

The agent must:

- Compare uploaded documents against the official checklist.
- Identify missing documents.
- Identify inconsistent names or dates.
- Flag unreadable or incomplete documents.
- Check expiry or validity where the applicable rule is known.
- Identify details requiring human verification.

Example output:

Document readiness:

- Identity proof: Available.
- Residence proof: Available.
- Income-related supporting document: Needs verification.
- Other required document: Missing.

Each result must explain why a document is required.

## FR-07: Application Form Assistant

The system must:

- Understand the official form's field structure.
- Map verified user information to corresponding fields.
- Generate structured application data.
- Explain difficult fields.
- Identify mandatory missing information.
- Allow user corrections.
- Generate a final application preview.

The system must not fabricate missing values.

## FR-08: Application Workflow Management

Maintain an application lifecycle.

Suggested internal states:

- INITIATED
- SERVICE_IDENTIFIED
- ELIGIBILITY_PENDING
- ELIGIBILITY_ASSESSED
- DOCUMENTS_PENDING
- DOCUMENTS_UPLOADED
- DOCUMENTS_VALIDATED
- DRAFT_READY
- AWAITING_USER_APPROVAL
- READY_FOR_OFFICIAL_PORTAL
- SUBMISSION_SIMULATED
- SUBMITTED_CONFIRMED
- UNDER_REVIEW
- APPROVED
- REJECTED
- CORRECTION_REQUIRED

Important distinctions:

- SUBMISSION_SIMULATED means the hackathon simulator accepted the request.
- SUBMITTED_CONFIRMED means an authorized government source confirmed submission.
- APPROVED and REJECTED must only be displayed when supported by a verified government status.

## FR-09: Multilingual Assistant

Initial languages:

- Marathi.
- Hindi.
- English.

The assistant must understand mixed-language queries.

Examples:

- "Mala income certificate pahije."
- "NCL certificate ke liye kya documents lagenge?"
- "मला जात प्रमाणपत्रासाठी अर्ज करायचा आहे."

Government terminology should be explained in simple language.

---

# 7. CORE DIFFERENTIATOR

## Intelligent Document Readiness and Dependency Engine

Do not build FormSathi as just another chatbot.

The main differentiator should be its ability to understand the complete certificate application journey.

Example:

A citizen wants an NCL certificate.

Instead of simply providing a generic checklist, FormSathi:

1. Understands the user's purpose.
2. Retrieves current official NCL requirements.
3. Checks which required information is already available.
4. Reads uploaded supporting documents.
5. Detects missing and inconsistent information.
6. Identifies the next application step.
7. Generates the appropriate application draft.

The same engine should work for income, caste and domicile certificates.

---

# 8. OVERALL TECHNICAL ARCHITECTURE

Use a modular architecture with a central AI orchestration layer.

```mermaid
flowchart TB
    USER[Citizen]
    FE[React / Next.js Frontend]
    API[FastAPI Backend]
    AUTH[Authentication and Consent]
    ORCH[LangGraph Orchestrator]

    USER --> FE
    FE --> API
    API --> AUTH
    API --> ORCH

    ORCH --> DISCOVERY[Service Discovery Agent]
    ORCH --> ELIGIBILITY[Eligibility Agent]
    ORCH --> DOC[Document Intelligence Agent]
    ORCH --> VALIDATION[Document Validation Agent]
    ORCH --> FORM[Form Assistant Agent]
    ORCH --> WORKFLOW[Workflow Agent]

    DISCOVERY --> RAG[Government Knowledge Base]
    ELIGIBILITY --> RULES[Eligibility Rules Engine]
    DOC --> OCR[OCR Engine]
    VALIDATION --> RULES
    VALIDATION --> DB[(PostgreSQL)]
    FORM --> DB
    WORKFLOW --> DB

    RAG --> VECTOR[(pgvector)]
    DOC --> STORAGE[Private Object Storage]

    ORCH --> PORTAL[Government Portal Adapter]
    PORTAL --> MOCK[Mock Government API]
    PORTAL --> REAL[Authorized Government APIs]
```

---

# 9. TECHNOLOGY STACK

| Component | Technology |
|---|---|
| Frontend | React / Next.js |
| UI | Tailwind CSS |
| Backend | Python + FastAPI |
| AI orchestration | LangGraph |
| LLM | OpenAI API or compatible model |
| OCR | PaddleOCR / Tesseract |
| Structured database | PostgreSQL |
| Vector database | pgvector |
| File storage | S3-compatible private storage |
| Authentication | Secure sessions / JWT |
| API documentation | FastAPI OpenAPI |
| Testing | Pytest |
| Tool integration | MCP |
| Development assistant | Kiro |

Use modular interfaces so components can be replaced independently.

---

# 10. AGENT ARCHITECTURE

## 10.1 Master Orchestrator

Use LangGraph to coordinate the workflow.

Responsibilities:

- Understand the user request.
- Select the appropriate service.
- Maintain state.
- Invoke specialized agents.
- Validate agent outputs.
- Request additional user information.
- Handle errors.
- Enforce approval checkpoints.

Avoid unrestricted autonomous loops.

## 10.2 Service Discovery Agent

Identifies the relevant government service.

Tools:

- Search government services.
- Retrieve service details.
- Retrieve official guidelines.

## 10.3 Eligibility Agent

Evaluates user information against official eligibility rules.

Tools:

- Eligibility rule evaluator.
- Required field checker.

## 10.4 Document Intelligence Agent

Extracts information from uploaded documents.

Tools:

- OCR.
- Document classification.
- Structured extraction.

## 10.5 Document Validation Agent

Validates document completeness and consistency.

Tools:

- Document checklist engine.
- Expiry validation.
- Cross-document consistency checks.

## 10.6 Form Assistant Agent

Creates structured application drafts.

Tools:

- Form field mapping.
- Field validation.
- Application draft generator.

## 10.7 Workflow Agent

Maintains application progress.

Tools:

- Workflow state management.
- Application status history.
- Authorized status lookup.

---

# 11. GOVERNMENT PORTAL INTEGRATION

The hackathon must not depend on access to government APIs.

Implement a GovernmentPortalAdapter abstraction.

It must support two integration modes.

## Mode A: Assisted Portal Mode

This is the primary MVP.

- User uploads documents to FormSathi.
- Documents are stored in FormSathi's private storage.
- AI extracts and validates information.
- FormSathi generates the application draft.
- User reviews the draft.
- User opens the official Aaple Sarkar portal.
- FormSathi guides the user through the official application process.

## Mode B: Authorized API Mode

Future integration.

When government approval and API credentials are available:

- Retrieve permitted service details.
- Upload documents through approved APIs.
- Submit application payloads through supported APIs.
- Retrieve official application references.
- Track official application status.

Never assume that public portal access provides public API access.

Never bypass CAPTCHA, OTP, authentication or other security controls.

## Mock Government API for Hackathon

Create a mock service that behaves like a government portal integration.

Example:

POST /mock-government/applications

Request:

```json
{
  "service_type": "INCOME_CERTIFICATE",
  "applicant": {
    "name": "Demo Applicant",
    "district": "Pune"
  },
  "documents": [
    "income_proof.pdf",
    "identity_proof.pdf"
  ],
  "user_approved": true
}
```

Response:

```json
{
  "application_id": "FS-MH-2026-0001",
  "portal": "AapleSarkar_SIMULATOR",
  "status": "SIMULATED_SUCCESS",
  "message": "Demo application received"
}
```

Clearly label all simulated results. Never represent mock submissions as genuine government submissions.

---

# 12. DATABASE ARCHITECTURE

Use PostgreSQL for structured data and private object storage for uploaded documents.

Suggested entities:

## Users

- id
- name
- email
- preferred_language
- created_at

## UserProfiles

- id
- user_id
- state
- district
- address
- relevant_profile_details

## GovernmentServices

- id
- service_name
- department
- official_url
- description
- last_verified_at

## ServiceRequirements

- id
- service_id
- requirement_type
- requirement_definition
- source_document_id
- effective_from
- effective_until

## UserDocuments

- id
- user_id
- document_type
- storage_reference
- extracted_data
- extraction_confidence
- verification_status
- uploaded_at

## Applications

- id
- user_id
- service_id
- application_status
- application_data
- created_at
- updated_at

## ApplicationDocuments

- id
- application_id
- document_id
- requirement_id
- validation_status

## GovernmentSubmissions

- id
- application_id
- integration_mode
- external_application_id
- submission_status
- submitted_at
- response_metadata

## ApplicationStatusHistory

- id
- application_id
- old_status
- new_status
- source
- timestamp

## KnowledgeDocuments

- id
- title
- department
- source_url
- document_version
- publication_date
- last_verified_at

## AuditLogs

- id
- user_id
- action
- timestamp
- metadata

Do not store passwords, OTPs or unnecessary sensitive information.

---

# 13. API DESIGN

Use REST APIs with FastAPI.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/services | List available government services |
| GET | /api/v1/services/{id} | Retrieve service details |
| POST | /api/v1/chat | Conversational assistant |
| POST | /api/v1/eligibility/check | Assess eligibility |
| POST | /api/v1/documents/upload | Upload document |
| POST | /api/v1/documents/extract | Extract document data |
| POST | /api/v1/documents/validate | Validate documents |
| GET | /api/v1/documents | List user's documents |
| POST | /api/v1/applications | Create application |
| POST | /api/v1/applications/{id}/draft | Generate application draft |
| GET | /api/v1/applications/{id} | Get application |
| GET | /api/v1/applications/{id}/tasks | Get pending tasks |
| POST | /api/v1/applications/{id}/approve | User approval |
| POST | /api/v1/applications/{id}/submit | Submit via configured adapter |
| GET | /api/v1/applications/{id}/status | Retrieve supported status |

All APIs must enforce authentication and user-level authorization.

---

# 14. MCP TOOL ARCHITECTURE

Use MCP servers to expose controlled capabilities to the AI agents.

### Government Knowledge MCP

- search_government_services
- get_service_requirements
- retrieve_official_guidelines
- get_source_metadata

### Document MCP

- classify_document
- extract_document_fields
- validate_document
- compare_document_fields

### Application MCP

- create_application_draft
- validate_application_fields
- generate_document_checklist
- get_application_tasks

### Government Portal MCP

- open_official_portal
- prepare_portal_payload
- submit_mock_application
- get_mock_application_status
- submit_authorized_application

Actual government submission tools must only be enabled when authorized integrations exist.

---

# 15. FRONTEND SCREENS

## Screen 1: Landing Page

Show:

- FormSathi introduction.
- Supported government services.
- Start application.
- Marathi, Hindi and English selection.

## Screen 2: Dashboard

Show:

- Active applications.
- Pending tasks.
- Uploaded documents.
- Document readiness.
- Recent application updates.

## Screen 3: AI Assistant

A conversational interface where users can explain what certificate they need.

## Screen 4: Service Details

Display:

- Service purpose.
- Eligibility conditions.
- Required documents.
- Official source.
- Application instructions.

## Screen 5: Document Center

Display:

- Uploaded files.
- Extracted information.
- Validation status.
- Missing documents.
- Manual correction option.

## Screen 6: Application Workspace

Display:

- Application draft.
- Form fields.
- Missing information.
- Review and approval.
- Official portal navigation.

## Screen 7: Application Tracking

Display:

- Internal workflow progress.
- Mock status for hackathon.
- Verified official status when available.

---

# 16. SECURITY AND PRIVACY

Government certificates may contain sensitive personal information.

Mandatory requirements:

1. HTTPS for data transmission.
2. Encryption at rest.
3. User-level document authorization.
4. Private document storage.
5. Short-lived signed download URLs.
6. Explicit consent before document processing.
7. No credentials or OTP collection.
8. No unnecessary sensitive data in application logs.
9. Document deletion functionality.
10. User-controlled application approval.
11. Human review for uncertain OCR results.
12. Clear disclosure that FormSathi is not a government portal.

Never fabricate caste, income, address, identity or certificate information.

---

# 17. TESTING STRATEGY

## Unit Tests

- Service discovery.
- Eligibility rule evaluation.
- Document extraction schemas.
- Document requirement matching.
- Expiry validation.
- Application field mapping.

## Integration Tests

- OCR to PostgreSQL.
- RAG retrieval with official citations.
- LangGraph agent orchestration.
- Document storage authorization.
- Mock government API.

## End-to-End Test

Test the following:

A citizen wants an income certificate.

1. User opens FormSathi.
2. User selects Income Certificate through conversation.
3. System retrieves official requirements.
4. User provides required profile information.
5. User uploads supporting documents.
6. OCR extracts information.
7. Validation agent identifies missing or inconsistent information.
8. User corrects the information.
9. Form assistant generates an application draft.
10. User approves the draft.
11. Mock government adapter accepts the demo payload.
12. Application workspace displays a simulated application ID and status.

Repeat the workflow for Caste Certificate and NCL Certificate.

Use synthetic documents for demonstrations.

---

# 18. HACKATHON DEMO PLAN

The demo should show the product solving an actual citizen problem.

### Demo Scenario

User:

"I want an NCL certificate for my college admission."

FormSathi:

- Understands the request.
- Retrieves official NCL requirements.
- Asks relevant questions.
- Generates a personalized checklist.
- Accepts uploaded documents.
- Extracts information.
- Identifies missing or inconsistent details.
- Explains the next step.
- Generates an application draft.
- Simulates the government submission after user approval.

### Demonstrate the Frankenstein category

Show how the product combines:

- LLM-based conversational understanding.
- RAG over official government rules.
- OCR and document extraction.
- Deterministic eligibility rules.
- Document dependency graph.
- LangGraph multi-agent orchestration.
- MCP tools.
- Mock government portal integration.

The combination must solve a single coherent problem rather than look like unrelated technologies stitched together.

---

# 19. DEVELOPMENT PHASES

### Phase 1: Foundation

- Initialize React/Next.js.
- Initialize FastAPI.
- Set up PostgreSQL.
- Create service and application models.
- Create basic UI.

### Phase 2: Knowledge Base

- Collect official Revenue Department service guidelines.
- Ingest PDFs and relevant official pages.
- Implement text extraction and chunking.
- Add embeddings and pgvector.
- Implement source-grounded retrieval.

### Phase 3: AI Agents

- Implement Service Discovery Agent.
- Implement Eligibility Agent.
- Implement Document Intelligence Agent.
- Implement Document Validation Agent.
- Implement Form Assistant Agent.
- Connect agents using LangGraph.

### Phase 4: Application Workflow

- Build document upload.
- Build personalized checklists.
- Build application draft generation.
- Build review and approval.
- Build application tracking.

### Phase 5: Mock Government Integration

- Create GovernmentPortalAdapter.
- Create mock submission API.
- Generate simulated application references.
- Implement simulated status updates.
- Clearly label simulated data.

### Phase 6: Final Demo

- Test income certificate workflow.
- Test caste certificate workflow.
- Test NCL certificate workflow.
- Add Marathi and Hindi.
- Improve user experience.
- Prepare synthetic demo documents.

---

# 20. DEFINITION OF DONE

The MVP is complete when:

- Users can select or describe a Revenue Department service.
- The system identifies the relevant official service.
- Official requirements are retrieved with references.
- Eligibility conditions are explained.
- Users can upload documents.
- OCR extracts structured information.
- The system identifies missing or inconsistent documents.
- A personalized checklist is generated.
- An application draft is generated.
- The user can review and approve the draft.
- A mock government integration accepts the approved demo payload.
- Simulated and actual government statuses are clearly distinguished.
- The application workflow is persisted and resumable.
- The primary user journey passes automated tests.

---

# 21. KIRO / AI CODING AGENT INSTRUCTIONS

You are the lead software architect and implementation agent for FormSathi.

Before writing code:

1. Read this document completely.
2. Analyze the requirements.
3. Identify ambiguous requirements and implementation risks.
4. Create a Kiro specification with requirements, design and tasks.
5. Propose the project structure.
6. Define typed schemas for agents and API contracts.
7. Define database migrations.
8. Define security boundaries.
9. Identify which integrations are mocked and which are real.

Implementation principles:

- Use Python and FastAPI for backend development.
- Use React/Next.js for frontend development.
- Use LangGraph for agent orchestration.
- Use PostgreSQL and pgvector.
- Keep OCR, LLM, vector database and portal integration modular.
- Use deterministic code for eligibility calculations.
- Use RAG for retrieving official information.
- Require human approval for sensitive actions.
- Use typed inputs and outputs for every agent.
- Write unit and integration tests.
- Do not implement fake government APIs without clearly identifying them as mock services.
- Do not hardcode scheme rules into prompts.
- Store scheme requirements with source and version metadata.
- Do not build all features in a single implementation step.

Build a functional vertical slice first: one certificate workflow from user request to application draft.

Then reuse the architecture for the remaining services.

---

# 22. LONG-TERM PRODUCT EXPANSION

The architecture must be reusable.

After Revenue Department services, extend it to:

**Education Department**
- Scholarships.
- Freeships.
- Tuition fee reimbursement.
- Hostel schemes.

**Agriculture Department**
- Farmer subsidies.
- Equipment assistance.
- Agricultural welfare schemes.

**Other Departments**
- Pension.
- Welfare benefits.
- Other public services.

The long-term vision is a unified AI government services companion.

**Build the intelligence engine once. Add government services as configurable workflows.**

---

# FINAL PRODUCT STATEMENT

FormSathi is an AI-powered citizen assistant that simplifies government certificate applications through conversational service discovery, official-rule retrieval, intelligent document processing, eligibility assessment and user-controlled application preparation.

It does not replace government authorities. It makes government services easier for citizens to access and understand.