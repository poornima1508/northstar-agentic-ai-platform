
import {
  LayoutDashboard,
  FileText,
  BrainCircuit,
  ClipboardCheck,
  History,
  Settings,
  ShieldCheck,
  LogOut,
} from 'lucide-react'

export type Page = 'Dashboard' | 'Invoices' | 'AI Investigations' | 'Approvals' | 'Audit History'

type SidebarProps = {
  activePage: Page
  onNavigate: (page: Page) => void
  onSignOut: () => void
}

const navigation = [
  { label: 'Dashboard', icon: LayoutDashboard, enabled: true },
  { label: 'Invoices', icon: FileText, enabled: true },
  { label: 'AI Investigations', icon: BrainCircuit, enabled: true },
  { label: 'Approvals', icon: ClipboardCheck, enabled: true },
  { label: 'Audit History', icon: History, enabled: true },
  { label: 'Settings', icon: Settings, enabled: false },
] as const

export default function Sidebar({
  activePage,
  onNavigate,
  onSignOut,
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
        <button
          type="button"
          onClick={onSignOut}
          className="mb-5 flex w-full items-center gap-3 rounded-lg px-4 py-3 text-left text-sm text-slate-300 transition hover:bg-slate-800 hover:text-white"
        >
          <LogOut size={19} />
          Sign Out
        </button>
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
