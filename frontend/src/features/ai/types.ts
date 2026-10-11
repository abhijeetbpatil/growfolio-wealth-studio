import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type AIStatus = S['AIStatusOut']
export type AskIn = S['AskIn']
export type AskOut = S['AskOut']
export type Message = S['MessageOut']
export type Conversation = S['ConversationOut']
export type ConversationDetail = S['ConversationDetail']
