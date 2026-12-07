import { Handle, Position, type NodeProps } from '@xyflow/react';
import {
  Box,
  Cloud,
  Cpu,
  Database,
  FolderKanban,
  Globe,
  HardDrive,
  KeyRound,
  Layers,
  Network,
  Server,
  Shield,
  Webhook,
  Zap,
} from 'lucide-react';

export interface StudioNodeData extends Record<string, unknown> {
  label: string;
  componentType: string;
  layer: string;
  replicas?: number;
  haEnabled?: boolean;
}

const TYPE_STYLES: Record<string, { border: string; badge: string; Icon: typeof Server }> = {
  frontend: { border: 'border-sky-500', badge: 'bg-sky-500/15 text-sky-400', Icon: Globe },
  backend: { border: 'border-indigo-500', badge: 'bg-indigo-500/15 text-indigo-400', Icon: Server },
  rest_service: { border: 'border-violet-500', badge: 'bg-violet-500/15 text-violet-400', Icon: Webhook },
  graphql_service: { border: 'border-fuchsia-500', badge: 'bg-fuchsia-500/15 text-fuchsia-400', Icon: Cpu },
  database: { border: 'border-emerald-500', badge: 'bg-emerald-500/15 text-emerald-400', Icon: Database },
  message_queue: { border: 'border-amber-500', badge: 'bg-amber-500/15 text-amber-400', Icon: Zap },
  auth_service: { border: 'border-rose-500', badge: 'bg-rose-500/15 text-rose-400', Icon: KeyRound },
  api_gateway: { border: 'border-cyan-500', badge: 'bg-cyan-500/15 text-cyan-400', Icon: Shield },
  load_balancer: { border: 'border-teal-500', badge: 'bg-teal-500/15 text-teal-400', Icon: Network },
  cache: { border: 'border-orange-500', badge: 'bg-orange-500/15 text-orange-400', Icon: Layers },
  microservice: { border: 'border-blue-500', badge: 'bg-blue-500/15 text-blue-400', Icon: Box },
  cloud_infra: { border: 'border-slate-400', badge: 'bg-slate-500/15 text-slate-300', Icon: Cloud },
  storage: { border: 'border-lime-500', badge: 'bg-lime-500/15 text-lime-400', Icon: HardDrive },
  external_integration: { border: 'border-pink-500', badge: 'bg-pink-500/15 text-pink-400', Icon: FolderKanban },
  group: { border: 'border-dashed border-slate-400', badge: 'bg-slate-500/15 text-slate-300', Icon: Box },
};

export function StudioNode({ data, selected }: NodeProps) {
  const nodeData = data as StudioNodeData;
  const style = TYPE_STYLES[nodeData.componentType] || TYPE_STYLES.backend;
  const Icon = style.Icon;

  return (
    <div
      className={`min-w-[190px] rounded-xl border-2 bg-white dark:bg-slate-900 px-3.5 py-2.5 shadow-md transition ${
        style.border
      } ${selected ? 'ring-2 ring-brand-500 ring-offset-2 ring-offset-slate-950' : ''}`}
    >
      <Handle type="target" position={Position.Left} className="!w-2.5 !h-2.5 !bg-brand-500" />
      <div className="flex items-start gap-2.5">
        <div className={`p-1.5 rounded-lg ${style.badge}`}>
          <Icon className="w-4 h-4" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-xs font-semibold truncate text-slate-900 dark:text-slate-100">{nodeData.label}</p>
          <div className="flex items-center gap-1.5 mt-1">
            <span className="text-[10px] uppercase tracking-wider px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {nodeData.componentType.replace('_', ' ')}
            </span>
            {nodeData.replicas && nodeData.replicas > 1 && (
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 font-medium">
                x{nodeData.replicas}
              </span>
            )}
          </div>
        </div>
      </div>
      <Handle type="source" position={Position.Right} className="!w-2.5 !h-2.5 !bg-brand-500" />
    </div>
  );
}
