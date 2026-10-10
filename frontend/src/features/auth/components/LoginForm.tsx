import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api/client'
import { applyServerErrors } from '@/lib/errors'
import { safeRedirect } from '@/routes/route-utils'

import { sessionQuery } from '../hooks/useSession'
import { fetchMe, login } from '../services/auth.api'

const schema = z.object({
  email: z.email('Enter a valid email address'),
  password: z.string().min(1, 'Enter your password'),
})
type Values = z.infer<typeof schema>

export function LoginForm({ redirect }: { redirect?: string }) {
  const qc = useQueryClient()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
  })

  const onSubmit = handleSubmit(async ({ email, password }) => {
    setFormError(null)
    try {
      await login(email, password)
      qc.setQueryData(sessionQuery.queryKey, await fetchMe())
      await navigate({ to: safeRedirect(redirect) })
    } catch (err) {
      setFormError(
        err instanceof ApiError && err.status === 401
          ? 'That email and password don’t match an account.'
          : applyServerErrors(err, setError, ['email', 'password']),
      )
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <FormField
        label="Email"
        type="email"
        autoComplete="email"
        error={formState.errors.email}
        {...register('email')}
      />
      <div className="grid gap-1.5">
        <FormField
          label="Password"
          type="password"
          autoComplete="current-password"
          error={formState.errors.password}
          {...register('password')}
        />
        <Link
          to="/forgot-password"
          className="w-fit text-sm text-primary underline-offset-4 hover:underline"
        >
          Forgot your password?
        </Link>
      </div>
      <Button type="submit" size="lg" disabled={formState.isSubmitting}>
        {formState.isSubmitting ? 'Signing in…' : 'Sign in'}
      </Button>
    </form>
  )
}
