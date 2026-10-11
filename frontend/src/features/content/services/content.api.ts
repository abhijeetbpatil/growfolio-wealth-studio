import { api, unwrap } from '@/lib/api/client'

import type { FaqInput, PostInput, PostStatus } from '../types'

export const BLOG_PAGE_SIZE = 12
export const ADMIN_PAGE_SIZE = 25

// ---- Readers
export const fetchPosts = (f: { q?: string; tag?: string; page: number }) =>
  unwrap(
    api.GET('/api/v1/content/blog', {
      params: {
        query: {
          q: f.q || undefined,
          tag: f.tag,
          limit: BLOG_PAGE_SIZE,
          offset: f.page * BLOG_PAGE_SIZE,
        },
      },
    }),
  )
export const fetchTags = () => unwrap(api.GET('/api/v1/content/blog/tags'))
export const fetchPost = (slug: string) =>
  unwrap(api.GET('/api/v1/content/blog/{slug}', { params: { path: { slug } } }))
export const fetchHelp = () => unwrap(api.GET('/api/v1/content/faqs'))
export const searchHelp = (q: string) =>
  unwrap(api.GET('/api/v1/content/help/search', { params: { query: { q } } }))

// ---- Admin. `tenant` only matters for super admins; the API ignores it for everyone else.
const scope = (tenant?: string) => ({ params: { query: { tenant_id: tenant } } })
const post = (id: string) => ({ params: { path: { post_id: id } } })
const faq = (id: string) => ({ params: { path: { faq_id: id } } })

export const adminPosts = (f: { tenant?: string; q?: string; status: PostStatus; page: number }) =>
  unwrap(
    api.GET('/api/v1/admin/content/posts', {
      params: {
        query: {
          tenant_id: f.tenant,
          q: f.q || undefined,
          status: f.status,
          limit: ADMIN_PAGE_SIZE,
          offset: f.page * ADMIN_PAGE_SIZE,
        },
      },
    }),
  )
export const adminPost = (id: string) =>
  unwrap(api.GET('/api/v1/admin/content/posts/{post_id}', post(id)))
export const createPost = ({ tenant, body }: { tenant?: string; body: PostInput }) =>
  unwrap(api.POST('/api/v1/admin/content/posts', { ...scope(tenant), body }))
export const updatePost = ({ id, body }: { id: string; body: Partial<PostInput> }) =>
  unwrap(api.PATCH('/api/v1/admin/content/posts/{post_id}', { ...post(id), body }))
export const deletePost = (id: string) =>
  unwrap(api.DELETE('/api/v1/admin/content/posts/{post_id}', post(id)))

export const adminFaqs = (tenant?: string) =>
  unwrap(api.GET('/api/v1/admin/content/faqs', scope(tenant)))
export const createFaq = ({ tenant, body }: { tenant?: string; body: FaqInput }) =>
  unwrap(api.POST('/api/v1/admin/content/faqs', { ...scope(tenant), body }))
export const updateFaq = ({ id, body }: { id: string; body: Partial<FaqInput> }) =>
  unwrap(api.PATCH('/api/v1/admin/content/faqs/{faq_id}', { ...faq(id), body }))
export const deleteFaq = (id: string) =>
  unwrap(api.DELETE('/api/v1/admin/content/faqs/{faq_id}', faq(id)))

export const helpQuestions = (tenant?: string) =>
  unwrap(api.GET('/api/v1/admin/content/help-questions', scope(tenant)))
export const clearHelpQuestions = ({ tenant, ids }: { tenant?: string; ids: string[] }) =>
  unwrap(
    api.POST('/api/v1/admin/content/help-questions/clear', { ...scope(tenant), body: { ids } }),
  )
