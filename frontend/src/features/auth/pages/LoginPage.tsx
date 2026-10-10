import { Link, getRouteApi } from '@tanstack/react-router'

import { LoginForm } from '../components/LoginForm'

const route = getRouteApi('/_public/login')

export function LoginPage() {
  const { redirect } = route.useSearch()
  return (
    <>
      <h1 className="text-3xl font-semibold">Sign in</h1>
      <p className="mt-2 mb-8 text-muted-foreground">Pick up your plan where you left it.</p>
      <LoginForm redirect={redirect} />
      <p className="mt-8 text-sm text-muted-foreground">
        New to Growfolio?{' '}
        <Link
          to="/register"
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          Create an account
        </Link>
      </p>
    </>
  )
}
