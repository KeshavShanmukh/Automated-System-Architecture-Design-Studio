export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string;
  is_active: boolean;
  totp_enabled: boolean;
  roles: string[];
  permissions: string[];
  created_at: string;
}

export interface Project {
  id: string;
  organization_id?: string | null;
  owner_id: string;
  name: string;
  slug: string;
  description: string;
  status: string;
  visibility: string;
  architecture_pattern: string;
  created_at: string;
  updated_at: string;
}

export interface ArchComponent {
  id: string;
  parent_group_id?: string | null;
  component_type: string;
  name: string;
  layer: string;
  x: number;
  y: number;
  width: number;
  height: number;
  properties_json: Record<string, unknown>;
  metadata_json: Record<string, unknown>;
}

export interface ArchConnection {
  id: string;
  source_component_id: string;
  target_component_id: string;
  label: string;
  protocol: string;
  direction: 'unidirectional' | 'bidirectional';
  relationship_type: string;
  properties_json: Record<string, unknown>;
}

export interface DiagramLayer {
  id: string;
  name: string;
  visible: boolean;
}

export interface ArchitectureDiagram {
  id: string;
  project_id: string;
  name: string;
  diagram_type: string;
  description: string;
  viewport_json: { x: number; y: number; zoom: number };
  layers_json: DiagramLayer[];
  updated_at: string;
  components: ArchComponent[];
  connections: ArchConnection[];
}

export interface ArchitectureIssue {
  id: string;
  rule_code: string;
  category: string;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  title: string;
  description: string;
  affected_components: string[];
  remediation: string;
  status: 'open' | 'acknowledged' | 'resolved';
}

export interface AnalysisResult {
  id: string;
  project_id: string;
  diagram_id: string | null;
  source_type: string;
  health_score: number;
  risk_level: string;
  metrics: Record<string, unknown>;
  summary: string;
  created_at: string;
  issues: ArchitectureIssue[];
}

export interface Recommendation {
  id: string;
  pattern_name: string;
  fit_score: number;
  reasons: string[];
  advantages: string[];
  disadvantages: string[];
  tradeoffs: string[];
  created_at: string;
}

export interface DependencyExplorerReport {
  diagram_id: string;
  diagram_name: string;
  node_count: number;
  edge_count: number;
  density: number;
  max_depth: number;
  cycles: string[][];
  unused_components: { id: string; name: string; component_type: string }[];
  overall_coupling_index: number;
  overall_risk_score: number;
  components: {
    component_id: string;
    name: string;
    component_type: string;
    layer: string;
    fan_in: number;
    fan_out: number;
    instability: number;
    depth: number;
    betweenness: number;
    is_isolated: boolean;
    in_cycle: boolean;
  }[];
  edges: {
    source_id: string;
    source_name: string;
    target_id: string;
    target_name: string;
    relationship_type: string;
    protocol: string;
    depth: number;
    is_circular: boolean;
    risk_score: number;
  }[];
}

export interface CodebaseScan {
  id: string;
  source_label: string;
  scan_mode: string;
  total_files: number;
  total_loc: number;
  languages: Record<string, { files: number; loc: number }>;
  report: {
    folders: string[];
    external_dependencies: string[];
    internal_edges: { source: string; target: string }[];
    circular_imports: string[][];
    average_maintainability_index: number;
    violations: { type: string; severity: string; source: string; target: string; message: string }[];
    modules: {
      path: string;
      language: string;
      loc: number;
      imports: string[];
      classes: string[];
      functions: string[];
      avg_complexity: number;
      maintainability_index: number;
      unsupported_syntax_notes: string[];
    }[];
  };
  created_at: string;
}

export interface DocumentationRecord {
  id: string;
  doc_type: string;
  title: string;
  format: string;
  content_text: string;
  created_at: string;
}

export interface ArchitectureVersion {
  id: string;
  version_number: number;
  tag: string;
  change_summary: string;
  diagram_count: number;
  created_at: string;
}

export interface PasskeyRecord {
  id: string;
  name: string;
  transports: string[];
  aaguid: string;
  sign_count: number;
  last_used_at: string | null;
  created_at: string;
  revoked_at: string | null;
}

export interface DashboardSummary {
  total_projects: number;
  total_diagrams: number;
  average_health_score: number;
  critical_issues: number;
  dependency_stats: { total_edges: number; circular_edges: number };
  pattern_distribution: { pattern: string; count: number }[];
  recent_analyses: {
    id: string;
    project_id: string;
    health_score: number;
    risk_level: string;
    issue_count: number;
    created_at: string;
  }[];
  recent_activity: {
    id: string;
    action: string;
    resource_type: string;
    resource_id: string;
    created_at: string;
  }[];
}

export type DecisionStatus = 'proposed' | 'accepted' | 'rejected' | 'deprecated' | 'superseded';

export interface ArchitectureDecision {
  id: string;
  project_id: string;
  number: number;
  title: string;
  status: DecisionStatus;
  context: string;
  decision: string;
  consequences: string;
  tags: string[];
  supersedes_id: string | null;
  created_at: string;
  updated_at: string;
}
