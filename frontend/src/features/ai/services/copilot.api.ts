import { api, unwrap } from '@/lib/api/client'

import type { AIStatus, AskIn, AskOut, Conversation, ConversationDetail } from '../types'

const conv = (id: string) => ({ params: { path: { conversation_id: id } } })

export const fetchStatus = (): Promise<AIStatus> => unwrap(api.GET('/api/v1/ai/status'))
export const ask = (body: AskIn): Promise<AskOut> =>
  unwrap(api.POST('/api/v1/ai/copilot', { body }))
export const fetchConversations = (): Promise<Conversation[]> =>
  unwrap(api.GET('/api/v1/ai/conversations'))
export const fetchConversation = (id: string): Promise<ConversationDetail> =>
  unwrap(api.GET('/api/v1/ai/conversations/{conversation_id}', conv(id)))
export const deleteConversation = (id: string): Promise<void> =>
  unwrap(api.DELETE('/api/v1/ai/conversations/{conversation_id}', conv(id)))
