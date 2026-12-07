import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  addEdge,
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  Copy,
  Grid,
  Layers,
  LayoutTemplate,
  Play,
  Plus,
  Redo2,
  Save,
  Sparkles,
  Trash2,
  Undo2,
  Wand2,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '../api/client';
import { StudioNode } from '../components/StudioNode';
import { useAuthStore } from '../stores/useAuthStore';
import { useStudioStore } from '../stores/useStudioStore';
import type { ArchComponent, ArchConnection, ArchitectureDiagram, Project } from '../types';

const PALETTE_TYPES = [
  { type: 'frontend', label: 'Frontend App', layer: 'presentation' },
  { type: 'api_gateway', label: 'API Gateway', layer: 'edge' },
  { type: 'load_balancer', label: 'Load Balancer', layer: 'edge' },
  { type: 'auth_service', label: 'Auth Service', layer: 'application' },
  { type: 'backend', label: 'Backend Service', layer: 'application' },
  { type: 'rest_service', label: 'REST Service', layer: 'application' },
  { type: 'graphql_service', label: 'GraphQL Service', layer: 'application' },
  { type: 'microservice', label: 'Microservice', layer: 'application' },
  { type: 'message_queue', label: 'Message Queue', layer: 'messaging' },
  { type: 'cache', label: 'Cache (Redis)', layer: 'data' },
  { type: 'database', label: 'Database', layer: 'data' },
  { type: 'storage', label: 'Object Storage', layer: 'data' },
  { type: 'cloud_infra', label: 'Cloud Infra', layer: 'external' },
  { type: 'external_integration', label: 'External API', layer: 'external' },
];

export function ArchitectureDesignerPage() {
  const navigate = useNavigate();
  const { activeProjectId, setActiveProjectId } = useAuthStore();
  const { gridSnap, toggleGridSnap, undo, redo, historyPast, historyFuture, commitSnapshot, copyComponent, clipboard } =
    useStudioStore();

  const [projects, setProjects] = useState<Project[]>([]);
  const [diagrams, setDiagrams] = useState<{ id: string; name: string; diagram_type: string }[]>([]);
  const [activeDiagram, setActiveDiagram] = useState<ArchitectureDiagram | null>(null);
  const [templates, setTemplates] = useState<{ id: string; name: string }[]>([]);
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [hiddenLayers, setHiddenLayers] = useState<Record<string, boolean>>({});
  const [newDiagName, setNewDiagName] = useState('');
  const [genOpen, setGenOpen] = useState(false);
  const [genType, setGenType] = useState('container');
  const [genServices, setGenServices] = useState('AuthService, OrderService, BillingService');
  const [statusMsg, setStatusMsg] = useState('');

  const nodeTypes = useMemo(() => ({ studioNode: StudioNode }), []);

  function syncFlowFromDiagram(diag: ArchitectureDiagram) {
    setActiveDiagram(diag);
    const rfNodes: Node[] = diag.components.map((c) => ({
      id: c.id,
      type: 'studioNode',
      position: { x: c.x, y: c.y },
      data: {
        label: c.name,
        componentType: c.component_type,
        layer: c.layer,
        replicas: Number((c.properties_json?.replicas as number) || 1),
        haEnabled: Boolean(c.properties_json?.ha_enabled),
      },
      hidden: Boolean(hiddenLayers[c.layer]),
    }));
    const rfEdges: Edge[] = diag.connections.map((e) => ({
      id: e.id,
      source: e.source_component_id,
      target: e.target_component_id,
      label: `${e.protocol}${e.label ? ` • ${e.label}` : ''}`,
      animated: e.protocol === 'AMQP' || e.relationship_type === 'async',
    }));
    setNodes(rfNodes);
    setEdges(rfEdges);
  }

  useEffect(() => {
    apiRequest<Project[]>('/projects').then((rows) => {
      setProjects(rows);
      if (!activeProjectId && rows.length > 0) setActiveProjectId(rows[0].id);
    });
    apiRequest<{ id: string; name: string }[]>('/templates').then(setTemplates);
  }, []);

  useEffect(() => {
    if (!activeProjectId) return;
    apiRequest<{ id: string; name: string; diagram_type: string }[]>(`/projects/${activeProjectId}/diagrams`).then(
      (list) => {
        setDiagrams(list);
        if (list.length > 0) {
          apiRequest<ArchitectureDiagram>(`/diagrams/${list[0].id}`).then(syncFlowFromDiagram);
        } else {
          setActiveDiagram(null);
          setNodes([]);
          setEdges([]);
        }
      },
    );
  }, [activeProjectId]);

  const onConnect = useCallback(
    (connection: Connection) => {
      setEdges((eds) => addEdge({ ...connection, label: 'HTTPS • calls' }, eds));
    },
    [setEdges],
  );

  function addComponent(ctype: string, label: string, layer: string) {
    const id = crypto.randomUUID();
    const newNode: Node = {
      id,
      type: 'studioNode',
      position: { x: 140 + (nodes.length % 4) * 230, y: 120 + Math.floor(nodes.length / 4) * 140 },
      data: { label, componentType: ctype, layer, replicas: 1 },
    };
    setNodes((nds) => [...nds, newNode]);
    setSelectedNodeId(id);
  }

  function handlePaste() {
    if (!clipboard) return;
    const id = crypto.randomUUID();
    setNodes((nds) => [
      ...nds,
      {
        id,
        type: 'studioNode',
        position: { x: clipboard.x + 40, y: clipboard.y + 40 },
        data: { label: `${clipboard.name} Copy`, componentType: clipboard.component_type, layer: clipboard.layer, replicas: 1 },
      },
    ]);
  }

  function deleteSelected() {
    if (!selectedNodeId) return;
    setNodes((nds) => nds.filter((n) => n.id !== selectedNodeId));
    setEdges((eds) => eds.filter((e) => e.source !== selectedNodeId && e.target !== selectedNodeId));
    setSelectedNodeId(null);
  }

  async function saveCanvas() {
    if (!activeDiagram) return;
    const components: ArchComponent[] = nodes.map((n) => {
      const d = n.data as Record<string, unknown>;
      return {
        id: n.id,
        component_type: String(d.componentType || 'backend'),
        name: String(d.label || 'Component'),
        layer: String(d.layer || 'application'),
        x: n.position.x,
        y: n.position.y,
        width: 200,
        height: 96,
        properties_json: { replicas: Number(d.replicas || 1), ha_enabled: Boolean(d.haEnabled) },
        metadata_json: {},
      };
    });
    const connections: ArchConnection[] = edges.map((e) => ({
      id: e.id,
      source_component_id: e.source,
      target_component_id: e.target,
      label: typeof e.label === 'string' ? e.label.split('•').pop()?.trim() || '' : '',
      protocol: typeof e.label === 'string' && e.label.includes('•') ? e.label.split('•')[0].trim() : 'HTTPS',
      direction: 'unidirectional',
      relationship_type: 'calls',
      properties_json: {},
    }));
    commitSnapshot(components, connections);
    const saved = await apiRequest<ArchitectureDiagram>(`/diagrams/${activeDiagram.id}/canvas`, {
      method: 'PUT',
      body: JSON.stringify({ components, connections }),
    });
    syncFlowFromDiagram(saved);
    setStatusMsg('Diagram saved to database.');
  }

  async function handleAutoLayout() {
    if (!activeDiagram) return;
    await saveCanvas();
    const laid = await apiRequest<ArchitectureDiagram>(`/diagrams/${activeDiagram.id}/auto-layout`, { method: 'POST' });
    syncFlowFromDiagram(laid);
    setStatusMsg('Topological auto-layout applied.');
  }

  async function handleRunAnalysis() {
    if (!activeDiagram) return;
    await saveCanvas();
    await apiRequest(`/diagrams/${activeDiagram.id}/analyze`, { method: 'POST' });
    navigate('/analysis');
  }

  async function handleCreateDiagram() {
    if (!activeProjectId || !newDiagName.trim()) return;
    const created = await apiRequest<ArchitectureDiagram>(`/projects/${activeProjectId}/diagrams`, {
      method: 'POST',
      body: JSON.stringify({ name: newDiagName, diagram_type: 'component' }),
    });
    setNewDiagName('');
    setDiagrams((d) => [{ id: created.id, name: created.name, diagram_type: created.diagram_type }, ...d]);
    syncFlowFromDiagram(created);
  }

  async function handleLoadTemplate(templateId: string) {
    if (!activeProjectId || !templateId) return;
    const created = await apiRequest<ArchitectureDiagram>(`/projects/${activeProjectId}/diagrams/from-template`, {
      method: 'POST',
      body: JSON.stringify({ template_id: templateId }),
    });
    setDiagrams((d) => [{ id: created.id, name: created.name, diagram_type: created.diagram_type }, ...d]);
    syncFlowFromDiagram(created);
    setStatusMsg('Loaded starter template.');
  }

  async function handleGenerateDiagram(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProjectId) return;
    const created = await apiRequest<ArchitectureDiagram>(`/projects/${activeProjectId}/diagrams/generate`, {
      method: 'POST',
      body: JSON.stringify({
        diagram_type: genType,
        name: `Generated ${genType.toUpperCase()}`,
        system_name: 'CorePlatform',
        services: genServices.split(',').map((s) => s.trim()).filter(Boolean),
        datastores: ['PrimaryDB'],
      }),
    });
    setGenOpen(false);
    setDiagrams((d) => [{ id: created.id, name: created.name, diagram_type: created.diagram_type }, ...d]);
    syncFlowFromDiagram(created);
    setStatusMsg('Auto-generated architecture diagram.');
  }

  const selectedNode = nodes.find((n) => n.id === selectedNodeId);

  return (
    <div className="space-y-4 h-[calc(100vh-8.5rem)] flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white dark:bg-slate-900 p-3 rounded-xl border border-slate-200 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={activeProjectId}
            onChange={(e) => setActiveProjectId(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>

          <select
            value={activeDiagram?.id || ''}
            onChange={(e) => apiRequest<ArchitectureDiagram>(`/diagrams/${e.target.value}`).then(syncFlowFromDiagram)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
          >
            {diagrams.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.diagram_type})
              </option>
            ))}
          </select>

          <div className="flex items-center gap-1">
            <input
              type="text"
              value={newDiagName}
              onChange={(e) => setNewDiagName(e.target.value)}
              placeholder="New diagram..."
              className="w-32 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1 text-xs"
            />
            <button onClick={handleCreateDiagram} className="p-1.5 rounded-lg bg-slate-800 text-white" title="Create diagram">
              <Plus className="w-3.5 h-3.5" />
            </button>
          </div>

          <select
            defaultValue=""
            onChange={(e) => {
              handleLoadTemplate(e.target.value);
              e.target.value = '';
            }}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
          >
            <option value="" disabled>
              Load Template...
            </option>
            {templates.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button onClick={undo} disabled={historyPast.length === 0} className="p-1.5 rounded border border-slate-700 disabled:opacity-40" title="Undo">
            <Undo2 className="w-3.5 h-3.5" />
          </button>
          <button onClick={redo} disabled={historyFuture.length === 0} className="p-1.5 rounded border border-slate-700 disabled:opacity-40" title="Redo">
            <Redo2 className="w-3.5 h-3.5" />
          </button>
          <button onClick={toggleGridSnap} className={`p-1.5 rounded border ${gridSnap ? 'border-brand-500 text-brand-400' : 'border-slate-700'}`} title="Toggle Grid Snap">
            <Grid className="w-3.5 h-3.5" />
          </button>
          <button onClick={() => setGenOpen((v) => !v)} className="px-2.5 py-1.5 rounded-lg border border-slate-700 text-xs flex items-center gap-1">
            <LayoutTemplate className="w-3.5 h-3.5" /> Generate
          </button>
          <button onClick={handleAutoLayout} className="px-2.5 py-1.5 rounded-lg border border-slate-700 text-xs flex items-center gap-1">
            <Wand2 className="w-3.5 h-3.5" /> Auto-Layout
          </button>
          <button onClick={saveCanvas} className="px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-xs font-semibold flex items-center gap-1">
            <Save className="w-3.5 h-3.5" /> Save
          </button>
          <button onClick={handleRunAnalysis} className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1">
            <Play className="w-3.5 h-3.5" /> Analyze
          </button>
        </div>
      </div>

      {statusMsg && <div className="text-xs text-emerald-400 px-1">{statusMsg}</div>}

      {genOpen && (
        <form onSubmit={handleGenerateDiagram} className="p-4 rounded-xl border border-brand-500/40 bg-slate-900 flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Diagram Type</label>
            <select value={genType} onChange={(e) => setGenType(e.target.value)} className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs">
              <option value="context">System Context</option>
              <option value="container">Container</option>
              <option value="component">Component</option>
              <option value="deployment">Deployment</option>
              <option value="erd">Database ERD</option>
              <option value="sequence">Sequence</option>
              <option value="dfd">Data Flow (DFD)</option>
              <option value="uml">UML Class/Module</option>
            </select>
          </div>
          <div className="flex-1 min-w-[220px]">
            <label className="block text-[11px] text-slate-400 mb-1">Services (comma separated)</label>
            <input value={genServices} onChange={(e) => setGenServices(e.target.value)} className="w-full rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs" />
          </div>
          <button type="submit" className="px-4 py-1.5 rounded-lg bg-brand-600 text-white text-xs font-semibold flex items-center gap-1">
            <Sparkles className="w-3.5 h-3.5" /> Synthesize Diagram
          </button>
        </form>
      )}

      <div className="flex-1 grid grid-cols-12 gap-4 min-h-0">
        <div className="col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 overflow-y-auto space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Components</p>
          <div className="space-y-1.5">
            {PALETTE_TYPES.map((item) => (
              <button
                key={item.type}
                onClick={() => addComponent(item.type, item.label, item.layer)}
                className="w-full text-left px-2.5 py-1.5 rounded-lg text-xs border border-slate-200 dark:border-slate-800 hover:border-brand-500 hover:bg-brand-500/10 transition"
              >
                + {item.label}
              </button>
            ))}
          </div>

          <div className="pt-3 border-t border-slate-200 dark:border-slate-800">
            <p className="text-xs font-semibold flex items-center gap-1.5 mb-2">
              <Layers className="w-3.5 h-3.5" /> Layers
            </p>
            {['presentation', 'edge', 'application', 'messaging', 'data', 'external'].map((layer) => (
              <label key={layer} className="flex items-center gap-2 text-xs py-0.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={!hiddenLayers[layer]}
                  onChange={() => {
                    const next = { ...hiddenLayers, [layer]: !hiddenLayers[layer] };
                    setHiddenLayers(next);
                    setNodes((nds) =>
                      nds.map((n) =>
                        (n.data as Record<string, unknown>).layer === layer ? { ...n, hidden: Boolean(next[layer]) } : n,
                      ),
                    );
                  }}
                />
                <span className="capitalize">{layer}</span>
              </label>
            ))}
          </div>
        </div>

        <div className="col-span-8 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-950 overflow-hidden">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedNodeId(node.id)}
            snapToGrid={gridSnap}
            snapGrid={[20, 20]}
            fitView
          >
            <Background gap={20} size={1} color="#334155" />
            <Controls />
            <MiniMap nodeColor="#6366f1" maskColor="rgba(15, 23, 42, 0.7)" />
          </ReactFlow>
        </div>

        <div className="col-span-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-3 space-y-3 overflow-y-auto">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Inspector</p>
          {selectedNode ? (
            <div className="space-y-3">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Component Name</label>
                <input
                  type="text"
                  value={String((selectedNode.data as Record<string, unknown>).label || '')}
                  onChange={(e) => {
                    const val = e.target.value;
                    setNodes((nds) =>
                      nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, label: val } } : n)),
                    );
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-transparent px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">Replicas (HA)</label>
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={Number((selectedNode.data as Record<string, unknown>).replicas || 1)}
                  onChange={(e) => {
                    const val = Number(e.target.value);
                    setNodes((nds) =>
                      nds.map((n) => (n.id === selectedNode.id ? { ...n, data: { ...n.data, replicas: val } } : n)),
                    );
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-transparent px-2.5 py-1.5 text-xs"
                />
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => {
                    const d = selectedNode.data as Record<string, unknown>;
                    copyComponent({
                      id: selectedNode.id,
                      component_type: String(d.componentType),
                      name: String(d.label),
                      layer: String(d.layer),
                      x: selectedNode.position.x,
                      y: selectedNode.position.y,
                      width: 200,
                      height: 96,
                      properties_json: {},
                      metadata_json: {},
                    });
                  }}
                  className="flex-1 py-1.5 rounded-lg border border-slate-700 text-xs flex items-center justify-center gap-1"
                >
                  <Copy className="w-3 h-3" /> Copy
                </button>
                <button
                  onClick={deleteSelected}
                  className="flex-1 py-1.5 rounded-lg bg-rose-600/20 text-rose-400 text-xs flex items-center justify-center gap-1"
                >
                  <Trash2 className="w-3 h-3" /> Delete
                </button>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a component node on the canvas to inspect properties.</p>
          )}
          {clipboard && (
            <button onClick={handlePaste} className="w-full py-1.5 rounded-lg border border-brand-500/40 text-brand-400 text-xs">
              Paste "{clipboard.name}"
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
