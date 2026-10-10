import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Plus, Search } from 'lucide-react'
import { useState } from 'react'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { Pager } from '@/components/shared/Pager'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { useMe } from '@/features/auth/hooks/useSession'
import { EntitySheet } from '@/features/wealth/components/EntitySheet'
import { RowActions } from '@/features/wealth/components/RowActions'
import { useDebounced } from '@/hooks/useDebounced'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'

import { PostForm } from '../components/PostForm'
import { publishedOn } from '../format'
import { adminPostQuery, adminPostsQuery, useDeletePost, usePublishPost } from '../hooks/useContent'
import { ADMIN_PAGE_SIZE } from '../services/content.api'
import type { PostRow, PostStatus } from '../types'

const STATUSES = [
  { value: 'all', label: 'All posts' },
  { value: 'published', label: 'Published' },
  { value: 'draft', label: 'Drafts' },
] as const

export function AdminPostsPage() {
  const me = useMe()
  const [tenant, setTenant] = useState<string>()
  const [status, setStatus] = useState<PostStatus>('all')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const term = useDebounced(q.trim(), 300)
  const { data, isError, isPlaceholderData } = useQuery({
    ...adminPostsQuery({ tenant, q: term, status, page }),
    placeholderData: keepPreviousData,
  })
  const [editing, setEditing] = useState<PostRow | 'new' | null>(null)
  const close = () => setEditing(null)
  const author = `${me.first_name} ${me.last_name}`.trim()

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Blog posts</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Drafts stay private until you publish them. Readers see published posts under Blog.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <TenantPicker
            value={tenant}
            emptyLabel="Your tenant"
            onChange={(t) => {
              setTenant(t)
              setPage(0)
            }}
          />
          <Button onClick={() => setEditing('new')}>
            <Plus aria-hidden />
            Write a post
          </Button>
        </div>
      </header>

      <div className="flex flex-wrap items-end gap-3">
        <div className="relative w-full sm:w-72">
          <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            aria-label="Search posts by title"
            placeholder="Search titles"
            className="pl-9"
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setPage(0)
            }}
          />
        </div>
        <div className="w-full sm:w-44">
          <NativeSelect
            label="Show"
            emptyLabel={null}
            options={STATUSES}
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as PostStatus)
              setPage(0)
            }}
          />
        </div>
      </div>

      <div
        className={cn(
          'overflow-x-auto rounded-lg border bg-card',
          isPlaceholderData && 'opacity-60',
        )}
      >
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Post
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Status
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Last edited
              </th>
              <th scope="col" className="px-4 py-3">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {isError ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-destructive">
                  Couldn’t load posts. Refresh the page to try again.
                </td>
              </tr>
            ) : !data ? null : data.items.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-muted-foreground">
                  {term ? `No posts match “${term}”.` : 'No posts here yet.'}
                </td>
              </tr>
            ) : (
              data.items.map((p) => (
                <PostRowView key={p.id} post={p} onEdit={() => setEditing(p)} />
              ))
            )}
          </tbody>
        </table>
      </div>
      <Pager page={page} total={data?.total ?? 0} size={ADMIN_PAGE_SIZE} onPage={setPage} />

      <EntitySheet
        wide
        open={editing !== null}
        onClose={close}
        title={editing && editing !== 'new' ? `Edit “${editing.title}”` : 'Write a post'}
      >
        {editing === 'new' ? (
          <PostForm tenant={tenant} author={author} onDone={close} />
        ) : editing ? (
          <EditPost key={editing.id} id={editing.id} author={author} onDone={close} />
        ) : null}
      </EntitySheet>
    </div>
  )
}

/** The list has no bodies, so editing loads the full post first. */
function EditPost({ id, author, onDone }: { id: string; author: string; onDone: () => void }) {
  const { data, isError } = useQuery({ ...adminPostQuery(id), staleTime: 0 })
  if (isError)
    return <p className="text-destructive">Couldn’t load this post. Close and try again.</p>
  if (!data) return <p className="text-muted-foreground">Loading the post…</p>
  return <PostForm post={data} author={author} onDone={onDone} />
}

function PostRowView({ post: p, onEdit }: { post: PostRow; onEdit: () => void }) {
  const del = useDeletePost()
  const publish = usePublishPost()
  return (
    <tr>
      <td className="px-4 py-3">
        <p className="font-medium">
          {p.title}
          {p.is_featured ? (
            <Badge variant="outline" className="ml-2 align-middle">
              Featured
            </Badge>
          ) : null}
        </p>
        <p className="text-muted-foreground">/blog/{p.slug}</p>
      </td>
      <td className="px-4 py-3 whitespace-nowrap">
        {p.is_published ? (
          <>
            <Badge variant="secondary">Published</Badge>
            <span className="mt-1 block text-muted-foreground">{publishedOn(p.published_at)}</span>
          </>
        ) : (
          <Badge variant="outline" className="text-muted-foreground">
            Draft
          </Badge>
        )}
      </td>
      <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">
        {formatDateTime(p.updated_at)}
      </td>
      <td className="px-4 py-3">
        <div className="flex items-center justify-end gap-1">
          {p.is_published ? (
            <Button variant="ghost" size="sm" asChild>
              <Link to="/blog/$slug" params={{ slug: p.slug }}>
                View
              </Link>
            </Button>
          ) : null}
          <Button
            variant="ghost"
            size="sm"
            disabled={publish.isPending}
            onClick={() => publish.mutate({ id: p.id, title: p.title, publish: !p.is_published })}
          >
            {p.is_published ? 'Unpublish' : 'Publish'}
          </Button>
          <RowActions
            name={p.title}
            onEdit={onEdit}
            deleting={del.isPending}
            onDelete={() => del.mutate({ id: p.id, name: p.title })}
          />
        </div>
      </td>
    </tr>
  )
}
