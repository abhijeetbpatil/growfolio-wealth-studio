import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/content.api'
import type { FaqInput, PostInput } from '../types'

// ---- Readers
export const postsQuery = (f: Parameters<typeof svc.fetchPosts>[0]) =>
  queryOptions({ queryKey: ['content', 'posts', f], queryFn: () => svc.fetchPosts(f) })
export const tagsQuery = queryOptions({ queryKey: ['content', 'tags'], queryFn: svc.fetchTags })
export const postQuery = (slug: string) =>
  queryOptions({ queryKey: ['content', 'post', slug], queryFn: () => svc.fetchPost(slug) })
export const helpQuery = queryOptions({ queryKey: ['content', 'faqs'], queryFn: svc.fetchHelp })
/** Word-level search over FAQs and published articles, for terms of two letters or more. */
export const helpSearchQuery = (q: string) =>
  queryOptions({
    queryKey: ['content', 'help-search', q],
    queryFn: () => svc.searchHelp(q),
    enabled: q.length >= 2,
    staleTime: 60_000,
  })

// ---- Admin
export const adminPostsQuery = (f: Parameters<typeof svc.adminPosts>[0]) =>
  queryOptions({ queryKey: ['admin', 'content', 'posts', f], queryFn: () => svc.adminPosts(f) })
/** The list leaves out bodies, so the editor fetches the full post. */
export const adminPostQuery = (id: string) =>
  queryOptions({ queryKey: ['admin', 'content', 'post', id], queryFn: () => svc.adminPost(id) })
/** Questions the help bot couldn't answer, for turning into FAQs. */
export const helpQuestionsQuery = (tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'content', 'help-questions', tenant ?? null],
    queryFn: () => svc.helpQuestions(tenant),
  })
export const adminFaqsQuery = (tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'content', 'faqs', tenant ?? null],
    queryFn: () => svc.adminFaqs(tenant),
  })

/**
 * Saves and deletes refresh the admin lists and what readers see.
 * Form errors are left to the form; delete errors are toasted.
 */
function useContentMutation<V, R>(
  fn: (v: V) => Promise<R>,
  done: (v: V) => string,
  toasts = false,
) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (_, v) => {
      toast.success(done(v))
      return Promise.all([
        qc.invalidateQueries({ queryKey: ['admin', 'content'] }),
        qc.invalidateQueries({ queryKey: ['content'] }),
      ])
    },
    onError: toasts
      ? (err: unknown) =>
          toast.error(err instanceof ApiError ? err.message : 'Could not delete it. Try again.')
      : undefined,
  })
}

type Save<T> = { id: null; tenant?: string; body: T } | { id: string; body: Partial<T> }
type Named = { id: string; name: string }

export const useSavePost = () =>
  useContentMutation(
    (v: Save<PostInput>) => (v.id === null ? svc.createPost(v) : svc.updatePost(v)),
    (v) => `Saved “${v.body.title ?? 'post'}”`,
  )
/** Publish or unpublish straight from the list. */
export const usePublishPost = () =>
  useContentMutation(
    (v: { id: string; title: string; publish: boolean }) =>
      svc.updatePost({ id: v.id, body: { is_published: v.publish } }),
    (v) => (v.publish ? `Published “${v.title}”` : `Moved “${v.title}” to drafts`),
    true,
  )
export const useDeletePost = () =>
  useContentMutation(
    (v: Named) => svc.deletePost(v.id),
    (v) => `Deleted “${v.name}”`,
    true,
  )

export const useSaveFaq = () =>
  useContentMutation(
    (v: Save<FaqInput>) => (v.id === null ? svc.createFaq(v) : svc.updateFaq(v)),
    () => 'Question saved',
  )
export const useDeleteFaq = () =>
  useContentMutation(
    (v: Named) => svc.deleteFaq(v.id),
    () => 'Question deleted',
    true,
  )
export const useClearHelpQuestions = () =>
  useContentMutation(
    (v: { tenant?: string; ids: string[] }) => svc.clearHelpQuestions(v),
    (v) => (v.ids.length === 1 ? 'Question cleared' : `${v.ids.length} questions cleared`),
    true,
  )
