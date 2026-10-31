import api from "./api";
import type { Document } from "../types";

export const uploadDocument = async (
  file: File,
  documentType: string
): Promise<{ document_id: string; document_type: string; verification_status: string }> => {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  const { data } = await api.post("/documents/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
};

export const extractDocument = async (documentId: string) => {
  const { data } = await api.post("/documents/extract", { document_id: documentId });
  return data;
};

export const listDocuments = async (): Promise<Document[]> => {
  const { data } = await api.get<Document[]>("/documents");
  return data;
};

export const deleteDocument = async (documentId: string): Promise<void> => {
  await api.delete(`/documents/${documentId}`);
};
