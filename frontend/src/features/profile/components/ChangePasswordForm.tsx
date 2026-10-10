import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { Button } from '@/components/ui/button'
import { useMe } from '@/features/auth/hooks/useSession'
import { changePassword, login } from '@/features/auth/services/auth.api'
import { ApiError } from '@/lib/api/client'
import { applyServerErrors } from '@/lib/errors'

const schema = z
  .object({
    current_password: z.string().min(1, 'Enter your current password'),
    new_password: z.string().min(10, 'Use at least 10 characters').max(128),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, {
    path: ['confirm'],
    message: 'Passwords don’t match',
  })
type Values = z.infer<typeof schema>

export function ChangePasswordForm() {
  const me = useMe()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async ({ current_password, new_password }) => {
    setFormError(null)
    try {
      await changePassword(current_password, new_password)
      // The server signs out every session, this one included; sign straight back in here.
      await login(me.email, new_password)
      reset()
      toast.success('Password changed. Other devices have been signed out.')
    } catch (err) {
      if (err instanceof ApiError && err.code === 'invalid_password') {
        setError('current_password', { message: 'That’s not your current password' })
        return
      }
      setFormError(applyServerErrors(err, setError, ['current_password', 'new_password']))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <FormError message={formError} />
      </div>
      <FormField
        label="Current password"
        type="password"
        autoComplete="current-password"
        error={e.current_password}
        {...register('current_password')}
      />
      <div className="hidden sm:block" />
      <FormField
        label="New password"
        type="password"
        autoComplete="new-password"
        hint="At least 10 characters."
        error={e.new_password}
        {...register('new_password')}
      />
      <FormField
        label="Confirm new password"
        type="password"
        autoComplete="new-password"
        error={e.confirm}
        {...register('confirm')}
      />
      <div>
        <Button type="submit" variant="outline" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Changing…' : 'Change password'}
        </Button>
      </div>
    </form>
  )
}
