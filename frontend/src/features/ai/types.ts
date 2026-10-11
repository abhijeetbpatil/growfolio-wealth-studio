import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type AIStatus = S['AIStatusOut']
export type AskIn = S['AskIn']
export type AskOut = S['AskOut']
export type Message = S['MessageOut']
export type Conversation = S['ConversationOut']
export type ConversationDetail = S['ConversationDetail']
export type AIAccess = S['AccessOut']
export type FeatureAccess = S['FeatureAccessOut']
export type AIEventName = S['EventIn']['event']

export type PostDraftIn = S['PostDraftIn']
export type PostDraftOut = S['PostDraftOut']
export type PickDraftIn = S['PickDraftIn']
export type PickDraftOut = S['PickDraftOut']
export type AdminQuestion = S['AdminQuestionIn']
export type AuditSearchOut = S['AuditSearchOut']
export type SalesAnswerOut = S['SalesAnswerOut']
export type Finding = S['FindingOut']
export type PickDraft = S['PickDraft']

export type Subject = S['SubjectIn']
export type Explanation = S['ExplainOut']
export type Driver = S['DriverOut']
export type Proposal = S['ProposalOut']
