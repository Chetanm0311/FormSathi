import { create } from "zustand";
import type { Application } from "../types";
import api from "../services/api";

interface ApplicationState {
  applications: Application[];
  currentApplication: Application | null;
  isLoading: boolean;
  fetchApplications: () => Promise<void>;
  createApplication: (serviceCode: string) => Promise<Application>;
  submitApplication: (applicationId: string) => Promise<void>;
}

export const useApplicationStore = create<ApplicationState>((set) => ({
  applications: [],
  currentApplication: null,
  isLoading: false,

  fetchApplications: async () => {
    set({ isLoading: true });
    try {
      const { data } = await api.get<Application[]>("/applications");
      set({ applications: data, isLoading: false });
    } catch {
      set({ isLoading: false });
    }
  },

  createApplication: async (serviceCode) => {
    const { data } = await api.post<Application>("/applications", {
      service_code: serviceCode,
    });
    set((s) => ({ applications: [data, ...s.applications], currentApplication: data }));
    return data;
  },

  submitApplication: async (applicationId) => {
    await api.post(`/applications/${applicationId}/submit`);
    set((s) => ({
      applications: s.applications.map((a) =>
        a.id === applicationId ? { ...a, application_status: "SUBMISSION_SIMULATED" as const } : a
      ),
    }));
  },
}));
