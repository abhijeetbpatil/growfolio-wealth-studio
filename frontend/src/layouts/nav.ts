import {
  BadgePercent,
  Bookmark,
  BotMessageSquare,
  Building2,
  Calculator,
  ChartColumn,
  ChartPie,
  CircleHelp,
  FileClock,
  Gauge,
  KeyRound,
  Landmark,
  LayoutDashboard,
  LibraryBig,
  MessagesSquare,
  MessageSquareText,
  Newspaper,
  ReceiptIndianRupee,
  ShieldCheck,
  Store,
  Target,
  UserRound,
  UsersRound,
  Wallet,
  WalletCards,
  type LucideIcon,
} from 'lucide-react'

import { ADMIN_PERMISSIONS } from '@/features/auth/hooks/useSession'
import type { Permission } from '@/features/auth/types'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** Shown when the user has this permission, or any one of a list. */
  permission?: Permission | readonly Permission[]
  /** Only highlight on this exact path, not its children. */
  exact?: boolean
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

// Features join the nav as they ship; nothing here points at an unbuilt page.
export const NAV: NavGroup[] = [
  {
    label: 'Plan',
    items: [
      { to: '/dashboard', label: 'Overview', icon: LayoutDashboard },
      { to: '/copilot', label: 'Ask Growfolio', icon: MessagesSquare },
      { to: '/calculators', label: 'Calculators', icon: Calculator },
      { to: '/plans', label: 'Saved plans', icon: Bookmark },
    ],
  },
  {
    label: 'Wealth',
    items: [
      { to: '/net-worth', label: 'Net worth', icon: Landmark },
      { to: '/portfolio', label: 'Portfolio', icon: ChartPie },
      { to: '/goals', label: 'Goals', icon: Target },
      { to: '/insurance', label: 'Insurance', icon: ShieldCheck },
      { to: '/tax', label: 'Income tax', icon: ReceiptIndianRupee },
    ],
  },
  {
    label: 'Shop',
    items: [
      { to: '/marketplace', label: 'Smart Picks', icon: Store },
      { to: '/wallet', label: 'Wallet', icon: Wallet },
    ],
  },
  {
    label: 'Learn',
    items: [
      { to: '/blog', label: 'Blog', icon: Newspaper },
      { to: '/help', label: 'Help', icon: CircleHelp },
    ],
  },
  {
    label: 'Account',
    items: [{ to: '/profile', label: 'Profile', icon: UserRound }],
  },
  {
    label: 'Admin',
    items: [
      {
        to: '/admin',
        label: 'Overview',
        icon: Gauge,
        permission: ADMIN_PERMISSIONS,
        exact: true,
      },
      { to: '/admin/users', label: 'Users', icon: UsersRound, permission: 'users.read' },
      { to: '/admin/roles', label: 'Roles', icon: KeyRound, permission: 'users.read' },
      { to: '/admin/tenants', label: 'Tenants', icon: Building2, permission: 'tenants.manage' },
      {
        to: '/admin/catalogue',
        label: 'Catalogue',
        icon: LibraryBig,
        permission: 'catalog.manage',
      },
      { to: '/admin/coupons', label: 'Coupons', icon: BadgePercent, permission: 'catalog.manage' },
      { to: '/admin/wallets', label: 'Wallets', icon: WalletCards, permission: 'wallet.manage' },
      { to: '/admin/sales', label: 'Sales', icon: ChartColumn, permission: 'sales.read' },
      { to: '/admin/blog', label: 'Blog posts', icon: Newspaper, permission: 'content.manage' },
      {
        to: '/admin/faqs',
        label: 'Help questions',
        icon: MessageSquareText,
        permission: 'content.manage',
      },
      { to: '/admin/audit', label: 'Audit log', icon: FileClock, permission: 'audit.read' },
      {
        to: '/admin/ai',
        label: 'AI operations',
        icon: BotMessageSquare,
        permission: 'ai.usage.read',
      },
    ],
  },
]
