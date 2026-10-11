import {
  Outlet,
  createRootRouteWithContext,
  createRoute,
  lazyRouteComponent,
  notFound,
} from '@tanstack/react-router'
import { z } from 'zod'

import { Toaster } from '@/components/ui/sonner'
import { aiAccessQuery } from '@/features/ai/hooks/useAiAccess'
import {
  aiStatusQuery,
  conversationQuery,
  conversationsQuery,
} from '@/features/ai/hooks/useCopilot'
import { catalogueQuery, planQuery, plansQuery } from '@/features/calculators/hooks/useCalculators'
import { helpQuery, postQuery, tagsQuery } from '@/features/content/hooks/useContent'
import { dashboardQuery, insightsQuery } from '@/features/dashboard/hooks/useDashboard'
import {
  cartQuery,
  pickQuery,
  picksQuery,
  purchasesQuery,
  shelvesQuery,
} from '@/features/marketplace/hooks/useMarketplace'
import { SORTS } from '@/features/marketplace/types'
import { profileQuery } from '@/features/profile/hooks/useProfile'
import { ADMIN_PERMISSIONS } from '@/features/auth/hooks/useSession'
import { taxPlanQuery, yearsQuery } from '@/features/tax-planner/hooks/useTax'
import { adminWalletQuery, entriesQuery, walletQuery } from '@/features/wallet/hooks/useWallet'
import {
  goalsQuery,
  historyQuery,
  insuranceQuery,
  netWorthQuery,
  portfolioQuery,
  templatesQuery,
} from '@/features/wealth/hooks/useWealth'
import { AdminLayout } from '@/layouts/AdminLayout'
import { DocumentLayout } from '@/layouts/DocumentLayout'
import { PublicLayout } from '@/layouts/PublicLayout'
import { UserLayout } from '@/layouts/UserLayout'
import { ApiError } from '@/lib/api/client'

import { NotFound, PageError, PagePending } from './RouteStates'
import {
  redirectIfSignedIn,
  requireAnyPermission,
  requirePermission,
  requireUser,
  type RouterContext,
} from './route-utils'

// Pages are code-split per route; layouts load eagerly.

const rootRoute = createRootRouteWithContext<RouterContext>()({
  component: () => (
    <>
      <Outlet />
      <Toaster position="top-center" />
    </>
  ),
  notFoundComponent: NotFound,
})

const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  beforeLoad: ({ context }) => redirectIfSignedIn(context),
  component: lazyRouteComponent(() => import('@/features/auth/pages/LandingPage'), 'LandingPage'),
})

// ---- Public (signed-out) pages
const publicRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: '_public',
  component: PublicLayout,
})

const loginRoute = createRoute({
  getParentRoute: () => publicRoute,
  path: 'login',
  validateSearch: z.object({ redirect: z.string().optional() }),
  beforeLoad: ({ context }) => redirectIfSignedIn(context),
  component: lazyRouteComponent(() => import('@/features/auth/pages/LoginPage'), 'LoginPage'),
})

const registerRoute = createRoute({
  getParentRoute: () => publicRoute,
  path: 'register',
  beforeLoad: ({ context }) => redirectIfSignedIn(context),
  component: lazyRouteComponent(() => import('@/features/auth/pages/RegisterPage'), 'RegisterPage'),
})

const forgotRoute = createRoute({
  getParentRoute: () => publicRoute,
  path: 'forgot-password',
  component: lazyRouteComponent(
    () => import('@/features/auth/pages/ForgotPasswordPage'),
    'ForgotPasswordPage',
  ),
})

const resetRoute = createRoute({
  getParentRoute: () => publicRoute,
  path: 'reset-password',
  validateSearch: z.object({ token: z.string().optional() }),
  component: lazyRouteComponent(
    () => import('@/features/auth/pages/ResetPasswordPage'),
    'ResetPasswordPage',
  ),
})

// ---- Public reading pages, signed in or not
const documentRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: '_doc',
  component: DocumentLayout,
  notFoundComponent: NotFound,
})

const privacyRoute = createRoute({
  getParentRoute: () => documentRoute,
  path: 'privacy',
  component: lazyRouteComponent(() => import('@/features/legal/pages/PrivacyPage'), 'PrivacyPage'),
})

const termsRoute = createRoute({
  getParentRoute: () => documentRoute,
  path: 'terms',
  component: lazyRouteComponent(() => import('@/features/legal/pages/TermsPage'), 'TermsPage'),
})

// ---- Signed-in app
const appRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: '_app',
  beforeLoad: ({ context, location }) => requireUser(context, location.href),
  component: UserLayout,
  pendingComponent: PagePending,
  errorComponent: PageError,
  notFoundComponent: NotFound,
})

const dashboardRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'dashboard',
  loader: ({ context: { queryClient } }) =>
    Promise.all([
      queryClient.ensureQueryData(dashboardQuery),
      queryClient.ensureQueryData(insightsQuery),
    ]),
  component: lazyRouteComponent(
    () => import('@/features/dashboard/pages/DashboardPage'),
    'DashboardPage',
  ),
})

const copilotRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'copilot',
  validateSearch: z.object({ c: z.string().optional() }),
  loaderDeps: ({ search }) => ({ c: search.c }),
  loader: ({ context: { queryClient }, deps }) =>
    Promise.all([
      queryClient.ensureQueryData(aiStatusQuery),
      queryClient.ensureQueryData(aiAccessQuery),
      queryClient.ensureQueryData(conversationsQuery),
      deps.c
        ? queryClient.ensureQueryData(conversationQuery(deps.c)).catch((err: unknown) => {
            // Someone else's conversation, a deleted one, or a mangled link: all look the same.
            if (err instanceof ApiError && (err.status === 404 || err.status === 422))
              throw notFound()
            throw err
          })
        : null,
    ]),
  component: lazyRouteComponent(() => import('@/features/ai/pages/CopilotPage'), 'CopilotPage'),
})

const profileRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'profile',
  loader: ({ context }) => context.queryClient.ensureQueryData(profileQuery),
  component: lazyRouteComponent(
    () => import('@/features/profile/pages/ProfilePage'),
    'ProfilePage',
  ),
})

const calculatorsRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'calculators',
  loader: ({ context }) => context.queryClient.ensureQueryData(catalogueQuery),
  component: lazyRouteComponent(
    () => import('@/features/calculators/pages/CalculatorsPage'),
    'CalculatorsPage',
  ),
})

const calculatorRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'calculators/$key',
  validateSearch: z.object({ plan: z.string().optional() }),
  loaderDeps: ({ search }) => ({ plan: search.plan }),
  loader: async ({ context: { queryClient }, params, deps }) => {
    const [catalogue] = await Promise.all([
      queryClient.ensureQueryData(catalogueQuery),
      deps.plan
        ? queryClient.ensureQueryData(planQuery(deps.plan)).catch((err: unknown) => {
            // Someone else's plan, a deleted one, or a mangled link: all look the same.
            if (err instanceof ApiError && (err.status === 404 || err.status === 422))
              throw notFound()
            throw err
          })
        : null,
    ])
    if (!catalogue.some((c) => c.key === params.key)) throw notFound()
  },
  component: lazyRouteComponent(
    () => import('@/features/calculators/pages/CalculatorPage'),
    'CalculatorPage',
  ),
})

const plansRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'plans',
  loader: ({ context }) =>
    Promise.all([
      context.queryClient.ensureQueryData(plansQuery),
      context.queryClient.ensureQueryData(catalogueQuery),
    ]),
  component: lazyRouteComponent(
    () => import('@/features/calculators/pages/SavedPlansPage'),
    'SavedPlansPage',
  ),
})

// ---- Wealth planner
const netWorthRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'net-worth',
  loader: ({ context: { queryClient } }) =>
    Promise.all([
      queryClient.ensureQueryData(netWorthQuery),
      queryClient.ensureQueryData(historyQuery),
    ]),
  component: lazyRouteComponent(
    () => import('@/features/wealth/pages/NetWorthPage'),
    'NetWorthPage',
  ),
})

const portfolioRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'portfolio',
  loader: ({ context }) => context.queryClient.ensureQueryData(portfolioQuery),
  component: lazyRouteComponent(
    () => import('@/features/wealth/pages/PortfolioPage'),
    'PortfolioPage',
  ),
})

const goalsRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'goals',
  loader: ({ context: { queryClient } }) =>
    Promise.all([
      queryClient.ensureQueryData(goalsQuery),
      queryClient.ensureQueryData(templatesQuery),
    ]),
  component: lazyRouteComponent(() => import('@/features/wealth/pages/GoalsPage'), 'GoalsPage'),
})

const insuranceRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'insurance',
  loader: ({ context }) => context.queryClient.ensureQueryData(insuranceQuery),
  component: lazyRouteComponent(
    () => import('@/features/wealth/pages/InsurancePage'),
    'InsurancePage',
  ),
})

// ---- Tax planner
const taxRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'tax',
  validateSearch: z.object({ fy: z.string().optional() }),
  loaderDeps: ({ search }) => ({ fy: search.fy }),
  loader: async ({ context: { queryClient }, deps }) => {
    const years = await queryClient.ensureQueryData(yearsQuery)
    const year = deps.fy
      ? years.find((y) => y.code === deps.fy)
      : (years.find((y) => y.is_current) ?? years[0])
    if (!year) throw notFound()
    await queryClient.ensureQueryData(taxPlanQuery(year.code))
  },
  component: lazyRouteComponent(
    () => import('@/features/tax-planner/pages/TaxPlannerPage'),
    'TaxPlannerPage',
  ),
})

// ---- Smart Picks and wallet
/** A pick or wallet that isn't yours (or doesn't exist) is a 404 either way. */
const notFoundOn404 = (err: unknown): never => {
  if (err instanceof ApiError && (err.status === 404 || err.status === 422)) throw notFound()
  throw err
}

const marketplaceSearch = z.object({
  shelf: z.string().optional().catch(undefined),
  category: z.enum(['equity', 'debt', 'hybrid', 'commodities']).optional().catch(undefined),
  sort: z.enum(SORTS).optional().catch(undefined),
  page: z.number().int().min(0).optional().catch(undefined),
})

const marketplaceRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'marketplace',
  validateSearch: marketplaceSearch,
  loaderDeps: ({ search }) => search,
  loader: ({ context: { queryClient }, deps }) =>
    Promise.all([
      queryClient.ensureQueryData(shelvesQuery),
      queryClient.ensureQueryData(picksQuery(deps)),
      queryClient.ensureQueryData(cartQuery()),
    ]),
  component: lazyRouteComponent(
    () => import('@/features/marketplace/pages/MarketplacePage'),
    'MarketplacePage',
  ),
})

const cartRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'marketplace/cart',
  loader: ({ context }) => context.queryClient.ensureQueryData(cartQuery()),
  component: lazyRouteComponent(() => import('@/features/marketplace/pages/CartPage'), 'CartPage'),
})

const purchasesRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'marketplace/purchases',
  loader: ({ context }) => context.queryClient.ensureQueryData(purchasesQuery(0)),
  component: lazyRouteComponent(
    () => import('@/features/marketplace/pages/PurchasesPage'),
    'PurchasesPage',
  ),
})

const pickRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'marketplace/$id',
  loader: ({ context, params }) =>
    context.queryClient.ensureQueryData(pickQuery(params.id)).catch(notFoundOn404),
  component: lazyRouteComponent(() => import('@/features/marketplace/pages/PickPage'), 'PickPage'),
})

const walletRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'wallet',
  loader: ({ context: { queryClient } }) =>
    Promise.all([
      queryClient.ensureQueryData(walletQuery),
      queryClient.ensureQueryData(entriesQuery(undefined, 0)),
    ]),
  component: lazyRouteComponent(() => import('@/features/wallet/pages/WalletPage'), 'WalletPage'),
})

// ---- Blog and help
const blogRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'blog',
  validateSearch: z.object({ tag: z.string().max(30).optional().catch(undefined) }),
  loader: ({ context }) => context.queryClient.ensureQueryData(tagsQuery),
  component: lazyRouteComponent(() => import('@/features/content/pages/BlogPage'), 'BlogPage'),
})

const postRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'blog/$slug',
  loader: ({ context, params }) =>
    context.queryClient.ensureQueryData(postQuery(params.slug)).catch(notFoundOn404),
  component: lazyRouteComponent(() => import('@/features/content/pages/PostPage'), 'PostPage'),
})

const helpRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'help',
  loader: ({ context }) => context.queryClient.ensureQueryData(helpQuery),
  component: lazyRouteComponent(() => import('@/features/content/pages/HelpPage'), 'HelpPage'),
})

// ---- Admin. Each page checks its own permission: a tenant admin may run the shop but not
// see users, say. The API enforces the same permissions for real.
const adminRoute = createRoute({
  getParentRoute: () => appRoute,
  path: 'admin',
  component: AdminLayout,
})

const adminOverviewRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: '/',
  beforeLoad: ({ context }) => requireAnyPermission(context, ADMIN_PERMISSIONS),
  component: lazyRouteComponent(
    () => import('@/features/admin-console/pages/AdminOverviewPage'),
    'AdminOverviewPage',
  ),
})

const adminBlogRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'blog',
  beforeLoad: ({ context }) => requirePermission(context, 'content.manage'),
  component: lazyRouteComponent(
    () => import('@/features/content/pages/AdminPostsPage'),
    'AdminPostsPage',
  ),
})

const adminFaqsRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'faqs',
  beforeLoad: ({ context }) => requirePermission(context, 'content.manage'),
  component: lazyRouteComponent(
    () => import('@/features/content/pages/AdminFaqsPage'),
    'AdminFaqsPage',
  ),
})

const adminAuditRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'audit',
  beforeLoad: ({ context }) => requirePermission(context, 'audit.read'),
  component: lazyRouteComponent(
    () => import('@/features/admin-console/pages/AuditLogPage'),
    'AuditLogPage',
  ),
})

const adminAiRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'ai',
  beforeLoad: ({ context }) => requirePermission(context, 'ai.usage.read'),
  component: lazyRouteComponent(
    () => import('@/features/admin-console/pages/AiOperationsPage'),
    'AiOperationsPage',
  ),
})

const adminRolesRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'roles',
  beforeLoad: ({ context }) => requirePermission(context, 'users.read'),
  component: lazyRouteComponent(
    () => import('@/features/admin-users/pages/RolesPage'),
    'RolesPage',
  ),
})

const adminUsersRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'users',
  beforeLoad: ({ context }) => requirePermission(context, 'users.read'),
  component: lazyRouteComponent(
    () => import('@/features/admin-users/pages/AdminUsersPage'),
    'AdminUsersPage',
  ),
})

const adminTenantsRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'tenants',
  beforeLoad: ({ context }) => requirePermission(context, 'tenants.manage'),
  component: lazyRouteComponent(
    () => import('@/features/admin-tenants/pages/AdminTenantsPage'),
    'AdminTenantsPage',
  ),
})

const adminCatalogueRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'catalogue',
  beforeLoad: ({ context }) => requirePermission(context, 'catalog.manage'),
  component: lazyRouteComponent(
    () => import('@/features/marketplace/pages/AdminCataloguePage'),
    'AdminCataloguePage',
  ),
})

const adminCouponsRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'coupons',
  beforeLoad: ({ context }) => requirePermission(context, 'catalog.manage'),
  component: lazyRouteComponent(
    () => import('@/features/marketplace/pages/AdminCouponsPage'),
    'AdminCouponsPage',
  ),
})

const adminSalesRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'sales',
  beforeLoad: ({ context }) => requirePermission(context, 'sales.read'),
  component: lazyRouteComponent(
    () => import('@/features/marketplace/pages/SalesPage'),
    'SalesPage',
  ),
})

const adminWalletsRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'wallets',
  beforeLoad: ({ context }) => requirePermission(context, 'wallet.manage'),
  component: lazyRouteComponent(
    () => import('@/features/wallet/pages/AdminWalletsPage'),
    'AdminWalletsPage',
  ),
})

const adminWalletRoute = createRoute({
  getParentRoute: () => adminRoute,
  path: 'wallets/$userId',
  beforeLoad: ({ context }) => requirePermission(context, 'wallet.manage'),
  loader: ({ context, params }) =>
    context.queryClient.ensureQueryData(adminWalletQuery(params.userId)).catch(notFoundOn404),
  component: lazyRouteComponent(
    () => import('@/features/wallet/pages/AdminWalletPage'),
    'AdminWalletPage',
  ),
})

export const routeTree = rootRoute.addChildren([
  indexRoute,
  publicRoute.addChildren([loginRoute, registerRoute, forgotRoute, resetRoute]),
  documentRoute.addChildren([privacyRoute, termsRoute]),
  appRoute.addChildren([
    dashboardRoute,
    copilotRoute,
    calculatorsRoute,
    calculatorRoute,
    plansRoute,
    netWorthRoute,
    portfolioRoute,
    goalsRoute,
    insuranceRoute,
    taxRoute,
    profileRoute,
    marketplaceRoute,
    cartRoute,
    purchasesRoute,
    pickRoute,
    walletRoute,
    blogRoute,
    postRoute,
    helpRoute,
    adminRoute.addChildren([
      adminOverviewRoute,
      adminBlogRoute,
      adminFaqsRoute,
      adminAuditRoute,
      adminAiRoute,
      adminUsersRoute,
      adminRolesRoute,
      adminTenantsRoute,
      adminCatalogueRoute,
      adminCouponsRoute,
      adminSalesRoute,
      adminWalletsRoute,
      adminWalletRoute,
    ]),
  ]),
])
