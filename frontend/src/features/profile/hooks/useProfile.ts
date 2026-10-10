import { queryOptions, useMutation, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'

import { sessionQuery } from '@/features/auth/hooks/useSession'

import { fetchProfile, updateProfile } from '../services/profile.api'
import type { ProfileUpdate } from '../types'

export const profileQuery = queryOptions({ queryKey: ['profile'] as const, queryFn: fetchProfile })

export const useProfile = () => useSuspenseQuery(profileQuery).data

export function useUpdateProfile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ProfileUpdate) => updateProfile(body),
    onSuccess: (profile) => {
      qc.setQueryData(profileQuery.queryKey, profile)
      // Name lives on the session user too (header, menu).
      void qc.invalidateQueries({ queryKey: sessionQuery.queryKey })
    },
  })
}
