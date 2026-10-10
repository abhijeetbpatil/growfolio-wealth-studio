import { zodResolver } from '@hookform/resolvers/zod'
import { Link } from '@tanstack/react-router'
import { MailCheck } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { Button } from '@/components/ui/button'
import { applyServerErrors } from '@/lib/errors'

import { forgotPassword } from '../services/auth.api'

const schema = z.object({ email: z.email('Enter a valid email address') })
type Values = z.infer<typeof schema>

export function ForgotPasswordPage() {
  const [sentTo, setSentTo] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<Values>({
    resolver: zodResolver(schema),
  })

  const onSubmit = handleSubmit(async ({ email }) => {
    setFormError(null)
    try {
      await forgotPassword(email)
      setSentTo(email)
    } catch (err) {
      setFormError(applyServerErrors(err, setError, ['email']))
    }
  })

  if (sentTo) {
    return (
      <div role="status">
        <MailCheck className="mb-4 size-8 text-primary" aria-hidden />
        <h1 className="text-3xl font-semibold">Check your email</h1>
        <p className="mt-2 text-muted-foreground">
          If an account exists for <strong className="text-foreground">{sentTo}</strong>, we’ve sent
          a link to reset the password. It works once and expires in 30 minutes.
        </p>
        <Button asChild variant="outline" className="mt-8">
          <Link to="/login">Back to sign in</Link>
        </Button>
      </div>
    )
  }

  return (
    <>
      <h1 className="text-3xl font-semibold">Reset your password</h1>
      <p className="mt-2 mb-8 text-muted-foreground">We’ll email you a link to choose a new one.</p>
      <form onSubmit={onSubmit} noValidate className="grid gap-5">
        <FormError message={formError} />
        <FormField
          label="Email"
          type="email"
          autoComplete="email"
          error={formState.errors.email}
          {...register('email')}
        />
        <Button type="submit" size="lg" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Sending link…' : 'Send reset link'}
        </Button>
      </form>
      <Link
        to="/login"
        className="mt-8 inline-block text-sm text-primary underline-offset-4 hover:underline"
      >
        Back to sign in
      </Link>
    </>
  )
}
