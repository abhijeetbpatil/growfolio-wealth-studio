import { Link } from '@tanstack/react-router'

import { RegisterForm } from '../components/RegisterForm'

export function RegisterPage() {
  return (
    <>
      <h1 className="text-3xl font-semibold">Create your account</h1>
      <p className="mt-2 mb-8 text-muted-foreground">
        Free to use. Your numbers stay private to you.
      </p>
      <RegisterForm />
      <p className="mt-4 text-sm text-muted-foreground">
        By creating an account you agree to the{' '}
        <Link to="/terms" className="font-medium text-primary underline-offset-4 hover:underline">
          terms of use
        </Link>{' '}
        and the{' '}
        <Link to="/privacy" className="font-medium text-primary underline-offset-4 hover:underline">
          privacy notice
        </Link>
        .
      </p>
      <p className="mt-8 text-sm text-muted-foreground">
        Already have an account?{' '}
        <Link to="/login" className="font-medium text-primary underline-offset-4 hover:underline">
          Sign in
        </Link>
      </p>
    </>
  )
}
