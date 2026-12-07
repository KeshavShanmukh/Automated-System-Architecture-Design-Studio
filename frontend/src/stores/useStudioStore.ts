import { create } from 'zustand';
import type { ArchComponent, ArchConnection, DiagramLayer } from '../types';

export interface CanvasSnapshot {
  components: ArchComponent[];
  connections: ArchConnection[];
}

interface StudioState {
  components: ArchComponent[];
  connections: ArchConnection[];
  layers: DiagramLayer[];
  historyPast: CanvasSnapshot[];
  historyFuture: CanvasSnapshot[];
  clipboard: ArchComponent | null;
  gridSnap: boolean;
  setDiagramData: (components: ArchComponent[], connections: ArchConnection[], layers: DiagramLayer[]) => void;
  commitSnapshot: (components: ArchComponent[], connections: ArchConnection[]) => void;
  undo: () => void;
  redo: () => void;
  copyComponent: (comp: ArchComponent) => void;
  toggleGridSnap: () => void;
  toggleLayerVisibility: (layerId: string) => void;
}

export const useStudioStore = create<StudioState>((set, get) => ({
  components: [],
  connections: [],
  layers: [],
  historyPast: [],
  historyFuture: [],
  clipboard: null,
  gridSnap: true,
  setDiagramData: (components, connections, layers) =>
    set({
      components,
      connections,
      layers,
      historyPast: [],
      historyFuture: [],
    }),
  commitSnapshot: (components, connections) => {
    const prev = get();
    set({
      historyPast: [...prev.historyPast.slice(-29), { components: prev.components, connections: prev.connections }],
      historyFuture: [],
      components,
      connections,
    });
  },
  undo: () => {
    const { historyPast, historyFuture, components, connections } = get();
    if (historyPast.length === 0) return;
    const previous = historyPast[historyPast.length - 1];
    set({
      components: previous.components,
      connections: previous.connections,
      historyPast: historyPast.slice(0, -1),
      historyFuture: [{ components, connections }, ...historyFuture.slice(0, 29)],
    });
  },
  redo: () => {
    const { historyPast, historyFuture, components, connections } = get();
    if (historyFuture.length === 0) return;
    const next = historyFuture[0];
    set({
      components: next.components,
      connections: next.connections,
      historyPast: [...historyPast.slice(-29), { components, connections }],
      historyFuture: historyFuture.slice(1),
    });
  },
  copyComponent: (comp) => set({ clipboard: comp }),
  toggleGridSnap: () => set((s) => ({ gridSnap: !s.gridSnap })),
  toggleLayerVisibility: (layerId) =>
    set((s) => ({
      layers: s.layers.map((l) => (l.id === layerId ? { ...l, visible: !l.visible } : l)),
    })),
}));
