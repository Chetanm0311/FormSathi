import { create } from "zustand";
import type {
  ChatMessage,
  ChatResponse,
  ChatStage,
  ChatDocument,
  CertificateType,
  ChecklistItem,
  CollectedField,
  SubmissionReceipt,
  WorkflowStep,
} from "../types";
import {
  fetchCurrentSession,
  sendMessage,
  uploadChatDocument,
  removeChatDocument,
  submitChat,
} from "../services/chatService";
import api from "../services/api";
import { useAuthStore } from "./authStore";
import { nanoid } from "./nanoid";

/** The part of the state that mirrors the server's snapshot after every turn. */
interface Snapshot {
  sessionId: string | null;
  applicationId: string | null;
  certificateType: CertificateType | null;
  currentStep: WorkflowStep | null;
  stage: ChatStage;
  collected: CollectedField[];
  checklist: ChecklistItem[];
  documents: ChatDocument[];
  canUpload: boolean;
  readyToSubmit: boolean;
  submission: SubmissionReceipt | null;
}

const EMPTY: Snapshot = {
  sessionId: null,
  applicationId: null,
  certificateType: null,
  currentStep: null,
  stage: "IDENTIFYING",
  collected: [],
  checklist: [],
  documents: [],
  canUpload: false,
  readyToSubmit: false,
  submission: null,
};

interface ChatState extends Snapshot {
  messages: ChatMessage[];
  /** Which user the messages above belong to, so they aren't shown to someone else. */
  ownerId: string | null;
  isRestoring: boolean;
  isLoading: boolean;
  isUploading: boolean;
  isSubmitting: boolean;
  language: string;
  setLanguage: (lang: string) => void;
  /** Reload the user's saved conversation from the server (after a page refresh). */
  restore: () => Promise<void>;
  /** Forget everything held in the browser (e.g. on sign out). Does not touch the server. */
  clearLocal: () => void;
  send: (message: string) => Promise<void>;
  upload: (documentType: string, file: File) => Promise<void>;
  removeDocument: (documentId: string) => Promise<void>;
  submit: () => Promise<void>;
  reset: () => Promise<void>;
}

/** Convert a server response to store fields. Every field is defaulted, so a missing one can't crash a render. */
const fromResponse = (res: ChatResponse): Snapshot => ({
  sessionId: res.session_id,
  applicationId: res.application_id ?? null,
  certificateType: res.certificate_type ?? null,
  currentStep: res.current_step ?? null,
  stage: res.stage ?? "IDENTIFYING",
  collected: res.collected ?? [],
  checklist: res.checklist ?? [],
  documents: res.documents ?? [],
  canUpload: res.can_upload ?? false,
  readyToSubmit: res.ready_to_submit ?? false,
  submission: res.submission ?? null,
});

const assistantMessage = (content: string): ChatMessage => ({
  id: nanoid(),
  role: "assistant",
  content,
  timestamp: new Date(),
});

const errorStatus = (err: unknown): number | undefined =>
  (err as { response?: { status?: number } })?.response?.status;

const errorDetail = (err: unknown, fallback: string): string => {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  return typeof detail === "string" ? detail : fallback;
};

export const useChatStore = create<ChatState>((set, get) => {
  /** Run one server call that returns a snapshot, with shared error handling. */
  const run = async (
    call: (sessionId: string) => Promise<ChatResponse>,
    busy: "isLoading" | "isUploading" | "isSubmitting",
    failMessage: string
  ): Promise<void> => {
    const sessionId = get().sessionId;
    if (!sessionId) return;
    set({ [busy]: true } as Partial<ChatState>);
    try {
      const res = await call(sessionId);
      set((s) => ({
        ...fromResponse(res),
        messages: [...s.messages, assistantMessage(res.reply)],
        [busy]: false,
      }));
    } catch (err) {
      if (errorStatus(err) === 410) {
        // The server forgot this conversation (e.g. it restarted): start over cleanly.
        set((s) => ({
          ...EMPTY,
          messages: [
            ...s.messages,
            assistantMessage("This conversation expired. Please tell me which certificate you need to start again."),
          ],
          [busy]: false,
        }));
        return;
      }
      set((s) => ({
        messages: [...s.messages, assistantMessage(errorDetail(err, failMessage))],
        [busy]: false,
      }));
    }
  };

  return {
    ...EMPTY,
    messages: [],
    ownerId: null,
    isRestoring: false,
    isLoading: false,
    isUploading: false,
    isSubmitting: false,
    language: "en",

    setLanguage: (lang) => set({ language: lang }),

    restore: async () => {
      // A different person signed in on this tab: drop the previous user's conversation.
      const userId = useAuthStore.getState().userId;
      if (get().ownerId !== userId) {
        get().clearLocal();
        set({ ownerId: userId });
      }
      // Already showing a conversation (e.g. navigating between pages): nothing to reload.
      if (get().sessionId || get().messages.length > 0) return;
      set({ isRestoring: true });
      try {
        const saved = await fetchCurrentSession();
        // The user may have started typing while this loaded; don't overwrite that.
        if (saved && !get().sessionId && get().messages.length === 0) {
          set({
            ...fromResponse(saved),
            messages: saved.history.map((m) => ({
              id: nanoid(),
              role: m.role,
              content: m.content,
              timestamp: new Date(),
            })),
          });
        }
      } catch {
        // No saved conversation or the server is unreachable: start fresh as before.
      } finally {
        set({ isRestoring: false });
      }
    },

    clearLocal: () =>
      set({ ...EMPTY, messages: [], isLoading: false, isUploading: false, isSubmitting: false }),

    send: async (message: string) => {
      const userMsg: ChatMessage = {
        id: nanoid(),
        role: "user",
        content: message,
        timestamp: new Date(),
      };
      set((s) => ({
        messages: [...s.messages, userMsg],
        isLoading: true,
        ownerId: useAuthStore.getState().userId,
      }));

      try {
        const { sessionId, language } = get();
        const res = await sendMessage(message, sessionId ?? undefined, language);
        set((s) => ({
          ...fromResponse(res),
          messages: [...s.messages, assistantMessage(res.reply)],
          isLoading: false,
        }));
      } catch (err) {
        if (errorStatus(err) === 410) {
          // Expired session: forget it and resend this message into a fresh conversation.
          set({ ...EMPTY, isLoading: false });
          try {
            const res = await sendMessage(message, undefined, get().language);
            set((s) => ({
              ...fromResponse(res),
              messages: [...s.messages, assistantMessage(res.reply)],
              isLoading: false,
            }));
            return;
          } catch {
            /* fall through to the generic error below */
          }
        }
        set((s) => ({
          messages: [
            ...s.messages,
            assistantMessage(errorDetail(err, "Sorry, something went wrong. Please try again.")),
          ],
          isLoading: false,
        }));
      }
    },

    upload: async (documentType, file) => {
      set((s) => ({
        messages: [
          ...s.messages,
          { id: nanoid(), role: "user", content: `📎 ${file.name}`, timestamp: new Date() },
        ],
      }));
      await run(
        (sid) => uploadChatDocument(sid, documentType, file),
        "isUploading",
        "Upload failed. Please check the file (PDF, JPG or PNG) and try again."
      );
    },

    removeDocument: async (documentId) => {
      await run((sid) => removeChatDocument(sid, documentId), "isUploading", "Couldn't remove that document.");
    },

    submit: async () => {
      await run((sid) => submitChat(sid), "isSubmitting", "Submission failed. Please try again.");
    },

    reset: async () => {
      const { sessionId } = get();
      if (sessionId) {
        try {
          await api.delete(`/chat/session/${sessionId}`);
        } catch {
          // Non-critical — just clear client side
        }
      }
      set({ ...EMPTY, messages: [], isLoading: false, isUploading: false, isSubmitting: false });
    },
  };
});
