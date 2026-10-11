import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type PostCard = S['PostCard']
export type PostDetail = S['PostDetail']
export type PostAdmin = S['PostAdmin']
export type PostRow = S['PostRow']
export type PostInput = S['PostCreate']
export type TagCount = S['TagCount']
export type Faq = S['FaqOut']
export type FaqPublic = S['FaqPublic']
export type FaqInput = S['FaqCreate']
export type HelpHit = S['HelpHit']
export type HelpQuestion = S['HelpQuestionOut']

export type PostStatus = 'all' | 'published' | 'draft'
