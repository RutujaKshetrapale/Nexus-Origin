import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import {
  Bot,
  Boxes,
  FileText,
  LayoutDashboard,
  LogIn,
  LogOut,
  ShieldAlert,
  ShieldCheck,
  ShoppingCart,
  Truck,
  Users,
} from 'lucide-react'
import { useAuth } from '../auth/authContext'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard },
  { to: '/suppliers', label: 'Suppliers', icon: Users },
  { to: '/procurement', label: 'Procurement', icon: ShoppingCart },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/shipments', label: 'Shipments', icon: Truck },
  { to: '/inventory', label: 'Inventory', icon: Boxes },
  { to: '/risk', label: 'Risk', icon: ShieldAlert },
  { to: '/ai-copilot', label: 'AI Copilot', icon: Bot },
  { to: '/identity', label: 'Identity & RBAC', icon: ShieldCheck },
]

export function AppShell({ children }: { children: ReactNode }) {
  const { isConfigured, isAuthenticated, user, authError, signIn, signOut, clearAuthError } =
    useAuth()

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <aside className="w-64 border-r border-slate-800 bg-slate-900/70 p-4">
        <div className="mb-6 border-b border-slate-800 pb-4">
          <p className="text-xs font-semibold uppercase tracking-widest text-cyan-400">
            Enterprise Platform
          </p>
          <h1 className="text-lg font-bold tracking-tight text-white">NEXUS ORIGIN</h1>
        </div>
        <nav className="space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-cyan-500/15 text-cyan-300'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-6 py-3">
          <span className="text-sm text-slate-400">Supply Chain Intelligence Workspace</span>
          <div className="flex items-center gap-3">
            <span className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1 text-xs text-slate-300">
              Entra ID: {isConfigured ? 'Configured' : 'Awaiting .env setup'}
            </span>
            {isAuthenticated ? (
              <div className="flex items-center gap-3">
                <span className="text-xs text-slate-300">{user?.name ?? user?.username}</span>
                <button
                  type="button"
                  onClick={() => void signOut()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign out
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => void signIn()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/20 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/30"
              >
                <LogIn className="h-3.5 w-3.5" />
                Sign in with Entra ID
              </button>
            )}
          </div>
        </header>

        {authError && (
          <div className="flex items-center justify-between border-b border-amber-500/30 bg-amber-500/10 px-6 py-2 text-xs text-amber-200">
            <span>{authError}</span>
            <button
              type="button"
              onClick={clearAuthError}
              className="font-medium underline hover:text-white"
            >
              Dismiss
            </button>
          </div>
        )}

        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  )
}
