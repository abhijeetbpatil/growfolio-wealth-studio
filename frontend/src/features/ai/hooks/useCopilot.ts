import { queryOptions, useMutation, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/copilot.api'
import type { ConversationDetail } from '../types'

// Whether AI is configured only changes on deploy.
export const aiStatusQuery = queryOptions({
  queryKey: ['ai', 'status'],
  queryFn: svc.fetchStatus,
  staleTime: Infinity,
})
export const conversationsQuery = queryOptions({
  queryKey: ['ai', 'conversations'],
  queryFn: svc.fetchConversations,
})
export const conversationQuery = (id: string) =>
  queryOptions({
    queryKey: ['ai', 'conversations', id] as const,
    queryFn: () => svc.fetchConversation(id),
  })

export const useAIStatus = () => useSuspenseQuery(aiStatusQuery).data
export const useConversations = () => useSuspenseQuery(conversationsQuery).data

export function useAsk() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.ask,
    onSuccess: (out) => {
      const key = conversationQuery(out.conversation.id).queryKey
      qc.setQueryData<ConversationDetail>(key, (prev) => ({
        ...out.conversation,
        disclaimer: out.disclaimer,
        messages: [...(prev?.messages ?? []), out.question, out.answer],
      }))
      return qc.invalidateQueries({ queryKey: conversationsQuery.queryKey, exact: true })
    },
  })
}

export function useDeleteConversation() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.deleteConversation,
    onSuccess: (_, id) => {
      qc.removeQueries({ queryKey: conversationQuery(id).queryKey })
      toast.success('Conversation deleted')
      return qc.invalidateQueries({ queryKey: conversationsQuery.queryKey, exact: true })
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : 'Could not delete it. Try again.'),
  })
}
