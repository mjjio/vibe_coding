import { create } from "zustand";
import type { User } from "./api";

type UIState = {
  user: User | null;
  selectedProject: number | null;
  createOpen: boolean;
  configOpen: boolean;
  setUser: (user: User | null) => void;
  selectProject: (id: number | null) => void;
  setCreateOpen: (open: boolean) => void;
  setConfigOpen: (open: boolean) => void;
};

export const useUIStore = create<UIState>((set) => ({
  user: null,
  selectedProject: null,
  createOpen: false,
  configOpen: false,
  setUser: (user) => set({ user }),
  selectProject: (selectedProject) => set({ selectedProject }),
  setCreateOpen: (createOpen) => set({ createOpen }),
  setConfigOpen: (configOpen) => set({ configOpen })
}));
