import { queryOptions } from '@tanstack/react-query'

import * as svc from '../services/marketplace.api'

export const salesQuery = (r: svc.SalesRange) =>
  queryOptions({ queryKey: ['admin', 'sales', 'report', r], queryFn: () => svc.fetchSales(r) })

export const saleOrdersQuery = (r: Parameters<typeof svc.fetchSaleOrders>[0]) =>
  queryOptions({
    queryKey: ['admin', 'sales', 'orders', r],
    queryFn: () => svc.fetchSaleOrders(r),
  })
