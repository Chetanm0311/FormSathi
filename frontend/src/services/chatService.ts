import api from "./api";
import type { ChatResponse } from "../types";

export const sendMessage = async (
  message: string,
  sessionId?: string,
  applicationId?: string,
  language: string = "en"
): Promise<ChatResponse> => {
  const { data } = await api.post<ChatResponse>("/chat", {
    message,
    session_id: sessionId,
    application_id: applicationId,
    language,
  });
  return data;
};
