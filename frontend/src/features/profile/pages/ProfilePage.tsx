import { Separator } from '@/components/ui/separator'

import { ChangePasswordForm } from '../components/ChangePasswordForm'
import { ProfileForm } from '../components/ProfileForm'
import { useProfile } from '../hooks/useProfile'

export function ProfilePage() {
  const profile = useProfile()
  return (
    <div className="grid gap-10">
      <header>
        <h1 className="text-3xl font-semibold">Profile</h1>
        <p className="mt-2 max-w-prose text-muted-foreground">
          The more you fill in, the more accurate your plans and estimates get. Only you can see
          these details.
        </p>
      </header>

      <ProfileForm profile={profile} />

      <Separator />

      <section className="grid gap-6 md:grid-cols-[14rem_minmax(0,1fr)]">
        <div>
          <h2 className="text-lg font-semibold">Password</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Changing it signs you out everywhere else.
          </p>
        </div>
        <ChangePasswordForm />
      </section>
    </div>
  )
}
