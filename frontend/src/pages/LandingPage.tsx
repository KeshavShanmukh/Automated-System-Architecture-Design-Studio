import { Link } from 'react-router-dom';
import { Activity, Boxes, Compass, FileCode2, KeyRound, Network, ShieldCheck, Sparkles } from 'lucide-react';

const HIGHLIGHTS = [
  { icon: Boxes, title: 'Visual Architecture Studio', desc: 'Drag-and-drop React Flow designer with 14+ component types, layers, grouping, auto-layout, undo/redo.' },
  { icon: Activity, title: 'Rule-Based Health Analysis', desc: 'Detects circular dependencies, SPOFs, tight coupling, missing security boundaries, and DB bottlenecks.' },
  { icon: Network, title: 'Graph Dependency Explorer', desc: 'NetworkX centrality, fan-in/fan-out instability, cycle detection, and orphan identification.' },
  { icon: Sparkles, title: '14-Pattern Advisor', desc: 'Constraint-driven scoring across Clean, Hexagonal, Microservices, Modular Monolith, CQRS, and DDD.' },
  { icon: FileCode2, title: '10-Language Codebase Scanner', desc: 'Safe non-executing static AST analysis for Python, TS, JS, Java, Go, C/C++, C#, PHP, and Ruby.' },
  { icon: KeyRound, title: 'WebAuthn Passkeys & Argon2id', desc: 'Standards-based FIDO2 passkeys, TOTP MFA, 6-role RBAC, and zero external API key dependencies.' },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 px-8 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-xl bg-brand-600">
            <Compass className="w-6 h-6 text-white" />
          </div>
          <span className="font-bold text-lg">Automated System Architecture Design Studio</span>
        </div>
        <div className="flex items-center gap-3">
          <Link to="/passkey-login" className="px-4 py-2 text-sm rounded-lg border border-slate-700 hover:bg-slate-800">
            Passkey Login
          </Link>
          <Link to="/login" className="px-4 py-2 text-sm rounded-lg border border-slate-700 hover:bg-slate-800">
            Sign In
          </Link>
          <Link to="/register" className="px-4 py-2 text-sm rounded-lg bg-brand-600 hover:bg-brand-500 font-semibold">
            Get Started
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-6xl mx-auto px-6 py-16">
        <div className="text-center max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-medium mb-6">
            <ShieldCheck className="w-4 h-4" />
            100% Local & On-Premise • Zero External AI or Auth API Keys
          </div>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-tight">
            Design, Analyze, and Validate Enterprise Software Architectures
          </h1>
          <p className="mt-5 text-lg text-slate-400">
            Eliminate circular dependencies, tight coupling, and architectural drift using deterministic graph theory,
            multi-language static analysis, automated diagram synthesis, and standards-based security.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Link to="/register" className="px-6 py-3 rounded-xl bg-brand-600 hover:bg-brand-500 font-semibold">
              Create Workspace Account
            </Link>
            <Link to="/login" className="px-6 py-3 rounded-xl border border-slate-700 hover:bg-slate-900 font-semibold">
              Open Studio
            </Link>
          </div>
        </div>

        <div className="mt-16 grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {HIGHLIGHTS.map(({ icon: Icon, title, desc }) => (
            <div key={title} className="p-6 rounded-2xl border border-slate-800 bg-slate-900/60">
              <div className="w-10 h-10 rounded-xl bg-brand-600/20 text-brand-400 flex items-center justify-center mb-4">
                <Icon className="w-5 h-5" />
              </div>
              <h2 className="font-semibold text-base">{title}</h2>
              <p className="mt-2 text-sm text-slate-400 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
