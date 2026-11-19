# FormSathi: Product

FormSathi is a conversational assistant that helps citizens of Maharashtra prepare government
certificate applications. It is a preparation tool. It is **not** the government portal, and in
this prototype nothing it submits is a real government submission.

## Who uses it

- **Citizen**: students, parents and first-time applicants who don't know which certificate they
  need, what the rules are, or which documents to bring. Uses English, Hindi or Marathi.
- **Admin**: plays the government officer in the demo. Reviews submitted applications, approves or
  rejects them, and gives the applicant a certificate or a reason.

## Certificates supported

All three are Maharashtra Revenue Department services on the Aaple Sarkar portal. The rules live in
`backend/app/knowledge_base/rules/*.json`.

| Certificate | Official turnaround | Issuing officer |
|---|---|---|
| Income | 15 days | Nayab Tahsildar |
| Caste | 45 days | Sub-Divisional Officer / Dy. Collector |
| Non-Creamy Layer (NCL) | 21 days | Sub Divisional Officer |

## The journey

1. The citizen says what they need, in any of the three languages.
2. The assistant works out whether they want to apply or are only asking a question.
3. It collects the details the rules need, then checks eligibility.
4. The citizen attaches documents in the chat. Each is read by OCR and checked against the
   applicant's name.
5. The citizen reviews the summary and submits.
6. An admin reviews it, helped by an advisory AI report, and approves or rejects it.
7. On approval the citizen downloads the certificate PDF. On rejection they see the reason.

A refresh or a server restart does not lose the conversation: it is saved in the database.

## Product rules

- **LLMs write words and understand language. Validators decide.** Eligibility, the document
  checklist, form mapping and identity checks are deterministic code driven by the rules JSON.
- Never invent eligibility rules, fees, processing times or document requirements. If the rules
  don't say, the assistant says it doesn't know and points to the official portal.
- Never fabricate a value the citizen did not give. Missing fields stay missing.
- The citizen approves before anything is submitted. The admin makes the final decision. The AI
  review is advisory only.
- Everything simulated is labelled as simulated. Certificates carry a SAMPLE watermark and a demo
  notice, and must not be presented as genuine.
- The application must keep working when no LLM is reachable. Every LLM reply has a scripted fallback.
- Personal details (names, addresses, income, ID numbers) stay out of prompts wherever possible.

## Not built yet

- Real submission to Aaple Sarkar (needs government authorisation). The portal adapter is a mock.
- Semantic search over official Government Resolutions. The database image includes pgvector, but
  no application code uses it yet.
- Services beyond the three above (Domicile, EWS, Residence and others).
