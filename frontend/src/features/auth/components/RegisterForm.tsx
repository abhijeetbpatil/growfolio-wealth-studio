import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api/client'
import { applyServerErrors } from '@/lib/errors'

import { sessionQuery } from '../hooks/useSession'
import { fetchMe, login, register as registerUser } from '../services/auth.api'

const name = z.string().trim().min(1, 'Required').max(100)
const schema = z.object({
  first_name: name,
  last_name: name,
  email: z.email('Enter a valid email address'),
  password: z.string().min(10, 'Use at least 10 characters').max(128),
})
type Values = z.infer<typeof schema>
const FIELDS = ['first_name', 'last_name', 'email', 'password'] as const

export function RegisterForm() {
  const qc = useQueryClient()
  const navigate = useNavigate()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    try {
      await registerUser(values)
      await login(values.email, values.password)
      qc.setQueryData(sessionQuery.queryKey, await fetchMe())
      await navigate({ to: '/profile' })
    } catch (err) {
      if (err instanceof ApiError && err.code === 'email_taken') {
        setError('email', { message: 'An account already uses this email. Sign in instead.' })
        return
      }
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          label="First name"
          autoComplete="given-name"
          error={formState.errors.first_name}
          {...register('first_name')}
        />
        <FormField
          label="Last name"
          autoComplete="family-name"
          error={formState.errors.last_name}
          {...register('last_name')}
        />
      </div>
      <FormField
        label="Email"
        type="email"
        autoComplete="email"
        error={formState.errors.email}
        {...register('email')}
      />
      <FormField
        label="Password"
        type="password"
        autoComplete="new-password"
        hint="At least 10 characters."
        error={formState.errors.password}
        {...register('password')}
      />
      <Button type="submit" size="lg" disabled={formState.isSubmitting}>
        {formState.isSubmitting ? 'Creating account…' : 'Create account'}
      </Button>
    </form>
  )
}
