import { zodResolver } from '@hookform/resolvers/zod'
import { Link, getRouteApi, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api/client'
import { applyServerErrors } from '@/lib/errors'

import { resetPassword } from '../services/auth.api'

const route = getRouteApi('/_public/reset-password')

const schema = z
  .object({
    new_password: z.string().min(10, 'Use at least 10 characters').max(128),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, {
    path: ['confirm'],
    message: 'Passwords don’t match',
  })
type Values = z.infer<typeof schema>

export function ResetPasswordPage() {
  const { token } = route.useSearch()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
  })

  const onSubmit = handleSubmit(async ({ new_password }) => {
    setFormError(null)
    try {
      await resetPassword(token ?? '', new_password)
      toast.success('Password changed. Sign in with your new password.')
      await navigate({ to: '/login' })
    } catch (err) {
      setFormError(
        err instanceof ApiError && err.code === 'invalid_token'
          ? 'This reset link has expired or was already used. Request a new one.'
          : applyServerErrors(err, setError, ['new_password']),
      )
    }
  })

  if (!token) {
    return (
      <>
        <h1 className="text-3xl font-semibold">This link is incomplete</h1>
        <p className="mt-2 mb-8 text-muted-foreground">
          Open the link from your email again, or request a new one.
        </p>
        <Button asChild>
          <Link to="/forgot-password">Request a new link</Link>
        </Button>
      </>
    )
  }

  return (
    <>
      <h1 className="text-3xl font-semibold">Choose a new password</h1>
      <p className="mt-2 mb-8 text-muted-foreground">You’ll be signed out on every other device.</p>
      <form onSubmit={onSubmit} noValidate className="grid gap-5">
        <FormError message={formError} />
        <FormField
          label="New password"
          type="password"
          autoComplete="new-password"
          hint="At least 10 characters."
          error={formState.errors.new_password}
          {...register('new_password')}
        />
        <FormField
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          error={formState.errors.confirm}
          {...register('confirm')}
        />
        <Button type="submit" size="lg" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Saving…' : 'Change password'}
        </Button>
      </form>
    </>
  )
}
