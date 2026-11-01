import api from "./api";
import type { ChatResponse } from "../types";

export const sendMessage = async (
  message: string,
  sessionId?: string,
  language: string = "en"
): Promise<ChatResponse> => {
  const { data } = await api.post<ChatResponse>("/chat", {
    message,
    session_id: sessionId,
    language,
  });
  return data;
};

/** Attach a document from inside the chat. `documentType` must be one of the checklist options. */
export const uploadChatDocument = async (
  sessionId: string,
  documentType: string,
  file: File
): Promise<ChatResponse> => {
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("document_type", documentType);
  form.append("file", file);
  // OCR can take a while the first time its model loads, so allow longer than the default.
  const { data } = await api.post<ChatResponse>("/chat/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120000,
  });
  return data;
};

export const removeChatDocument = async (
  sessionId: string,
  documentId: string
): Promise<ChatResponse> => {
  const { data } = await api.delete<ChatResponse>(
    `/chat/session/${sessionId}/documents/${documentId}`
  );
  return data;
};

/** The user's final approval: stores the application and sends it to the (simulated) portal. */
export const submitChat = async (sessionId: string): Promise<ChatResponse> => {
  const { data } = await api.post<ChatResponse>("/chat/submit", { session_id: sessionId });
  return data;
};
