import { Outlet } from '@tanstack/react-router'

/** Admin area inside the user shell. Access is enforced by the route guard and, authoritatively, by RBAC on the API. */
export function AdminLayout() {
  return <Outlet />
}
