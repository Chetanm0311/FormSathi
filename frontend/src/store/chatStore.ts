import { create } from "zustand";
import type { ChatMessage, CertificateType, WorkflowStep } from "../types";
import { sendMessage } from "../services/chatService";
import api from "../services/api";
import { nanoid } from "./nanoid";

interface ChatState {
  messages: ChatMessage[];
  sessionId: string | null;
  applicationId: string | null;
  certificateType: CertificateType | null;
  currentStep: WorkflowStep | null;
  pendingQuestions: string[];
  suggestedDocuments: string[];
  isLoading: boolean;
  language: string;
  setLanguage: (lang: string) => void;
  send: (message: string) => Promise<void>;
  reset: () => Promise<void>;
}

export const useChatStore = create<ChatState>((set, get) => ({
  messages: [],
  sessionId: null,
  applicationId: null,
  certificateType: null,
  currentStep: null,
  pendingQuestions: [],
  suggestedDocuments: [],
  isLoading: false,
  language: "en",

  setLanguage: (lang) => set({ language: lang }),

  send: async (message: string) => {
    const userMsg: ChatMessage = {
      id: nanoid(),
      role: "user",
      content: message,
      timestamp: new Date(),
    };
    set((s) => ({ messages: [...s.messages, userMsg], isLoading: true }));

    try {
      const { sessionId, applicationId, language } = get();
      const res = await sendMessage(
        message,
        sessionId ?? undefined,
        applicationId ?? undefined,
        language
      );

      const aiMsg: ChatMessage = {
        id: nanoid(),
        role: "assistant",
        content: res.reply,
        timestamp: new Date(),
      };

      set((s) => ({
        messages: [...s.messages, aiMsg],
        sessionId: res.session_id,
        applicationId: res.application_id ?? s.applicationId,
        certificateType: (res.certificate_type as CertificateType) ?? s.certificateType,
        currentStep: (res.current_step as WorkflowStep) ?? s.currentStep,
        pendingQuestions: res.pending_questions,
        suggestedDocuments: res.suggested_documents,
        isLoading: false,
      }));
    } catch {
      set((s) => ({
        messages: [
          ...s.messages,
          {
            id: nanoid(),
            role: "assistant" as const,
            content: "Sorry, something went wrong. Please try again.",
            timestamp: new Date(),
          },
        ],
        isLoading: false,
      }));
    }
  },

  reset: async () => {
    const { sessionId } = get();
    // Tell the backend to clear the session state
    if (sessionId) {
      try {
        await api.delete(`/chat/session/${sessionId}`);
      } catch {
        // Non-critical — just clear client side
      }
    }
    set({
      messages: [],
      sessionId: null,
      applicationId: null,
      certificateType: null,
      currentStep: null,
      pendingQuestions: [],
      suggestedDocuments: [],
    });
  },
}));
