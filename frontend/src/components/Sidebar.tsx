
import {
  LayoutDashboard,
  FileText,
  BrainCircuit,
  ClipboardCheck,
  History,
  Settings,
  ShieldCheck,
} from 'lucide-react'

export type Page = 'Dashboard' | 'Invoices' | 'AI Investigations'

type SidebarProps = {
  activePage: Page
  onNavigate: (page: Page) => void
}

const navigation = [
  { label: 'Dashboard', icon: LayoutDashboard, enabled: true },
  { label: 'Invoices', icon: FileText, enabled: true },
  { label: 'AI Investigations', icon: BrainCircuit, enabled: true },
  { label: 'Approvals', icon: ClipboardCheck, enabled: false },
  { label: 'Audit History', icon: History, enabled: false },
  { label: 'Settings', icon: Settings, enabled: false },
] as const

export default function Sidebar({
  activePage,
  onNavigate,
}: SidebarProps) {
  return (
    <aside className="flex min-h-screen w-64 shrink-0 flex-col bg-slate-950 p-5 text-white">
      <div className="mb-10 flex items-center gap-3">
        <div className="rounded-xl bg-blue-600 p-2">
          <ShieldCheck size={24} />
        </div>

        <div>
          <h1 className="text-lg font-bold">NORTHSTAR</h1>
          <p className="text-xs text-slate-400">
            Finance Intelligence
          </p>
        </div>
      </div>

      <p className="mb-4 text-xs font-semibold uppercase tracking-widest text-slate-500">
        Workspace
      </p>

      <nav aria-label="Main navigation" className="space-y-2">
        {navigation.map(({ label, icon: Icon, enabled }) => (
          <button
            key={label}
            type="button"
            disabled={!enabled}
            onClick={() => {
              if (enabled) onNavigate(label)
            }}
            aria-current={activePage === label ? 'page' : undefined}
            className={`flex w-full items-center gap-3 rounded-lg px-4 py-3 text-left text-sm transition ${
              activePage === label
                ? 'bg-blue-600 text-white'
                : enabled
                  ? 'text-slate-300 hover:bg-slate-800'
                  : 'cursor-not-allowed text-slate-600'
            }`}
          >
            <Icon size={19} />
            {label}
          </button>
        ))}
      </nav>

      <div className="mt-auto border-t border-slate-800 pt-5">
        <p className="text-xs text-slate-400">
          Northstar Global Manufacturing
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Frontend prototype
        </p>
      </div>
    </aside>
  )
}
