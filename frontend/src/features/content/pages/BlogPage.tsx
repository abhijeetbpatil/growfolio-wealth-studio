import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { Search } from 'lucide-react'
import { useState } from 'react'

import { Pager } from '@/components/shared/Pager'
import { Input } from '@/components/ui/input'
import { useDebounced } from '@/hooks/useDebounced'
import { cn } from '@/lib/utils'

import { PostMeta, TagLinks } from '../components/PostMeta'
import { postsQuery, tagsQuery } from '../hooks/useContent'
import { BLOG_PAGE_SIZE } from '../services/content.api'
import type { PostCard } from '../types'

const route = getRouteApi('/_app/blog')

export function BlogPage() {
  const { tag } = route.useSearch()
  const tags = useQuery(tagsQuery)

  return (
    <div className="grid gap-8">
      <header className="max-w-2xl">
        <h1 className="text-3xl font-semibold">Blog</h1>
        <p className="mt-1 text-muted-foreground">
          Plain-language notes on saving, investing and tax from the Growfolio team.
        </p>
      </header>

      {tags.data?.length ? (
        <nav aria-label="Filter by topic">
          <ul className="flex flex-wrap gap-2">
            <TagChip label="All topics" active={!tag} />
            {tags.data.map((t) => (
              <TagChip
                key={t.tag}
                tag={t.tag}
                label={t.tag}
                count={t.posts}
                active={tag === t.tag}
              />
            ))}
          </ul>
        </nav>
      ) : null}

      {/* Keyed by tag so search and page start fresh on a new topic. */}
      <PostList key={tag ?? ''} tag={tag} />
    </div>
  )
}

function TagChip({
  tag,
  label,
  count,
  active,
}: {
  tag?: string
  label: string
  count?: number
  active: boolean
}) {
  return (
    <li>
      <Link
        to="/blog"
        search={tag ? { tag } : {}}
        aria-current={active ? 'page' : undefined}
        className={cn(
          'inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm',
          active
            ? 'border-primary bg-primary text-primary-foreground'
            : 'text-muted-foreground hover:border-primary hover:text-foreground',
        )}
      >
        {label}
        {count !== undefined ? <span className="num text-xs opacity-80">{count}</span> : null}
      </Link>
    </li>
  )
}

function PostList({ tag }: { tag?: string }) {
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const term = useDebounced(q.trim(), 300)
  const { data, isError, isPlaceholderData } = useQuery({
    ...postsQuery({ q: term, tag, page }),
    placeholderData: keepPreviousData,
  })
  const [lead, ...rest] = data?.items ?? []
  // The first card on the first unfiltered page gets the wide treatment.
  const showLead = page === 0 && !term && lead

  return (
    <div className="grid gap-6">
      <div className="relative sm:w-80">
        <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
        <Input
          type="search"
          aria-label="Search posts"
          placeholder="Search posts"
          className="pl-9"
          value={q}
          onChange={(e) => {
            setQ(e.target.value)
            setPage(0)
          }}
        />
      </div>

      {isError ? (
        <p role="alert" className="text-destructive">
          Couldn’t load posts. Refresh the page to try again.
        </p>
      ) : !data ? null : data.items.length === 0 ? (
        <p className="py-12 text-center text-muted-foreground">
          {term
            ? `No posts match “${term}”.`
            : tag
              ? `No posts about “${tag}” yet.`
              : 'No posts yet.'}
        </p>
      ) : (
        <div className={cn('grid gap-6', isPlaceholderData && 'opacity-60')}>
          {showLead ? <LeadPost post={lead} /> : null}
          <ul className="grid gap-x-8 gap-y-10 md:grid-cols-2 xl:grid-cols-3">
            {(showLead ? rest : data.items).map((p) => (
              <li key={p.id}>
                <PostItem post={p} />
              </li>
            ))}
          </ul>
        </div>
      )}
      <Pager page={page} total={data?.total ?? 0} size={BLOG_PAGE_SIZE} onPage={setPage} />
    </div>
  )
}

function Cover({ post, className }: { post: PostCard; className?: string }) {
  if (!post.cover_image_url) return null
  return (
    <img
      src={post.cover_image_url}
      alt=""
      loading="lazy"
      className={cn('w-full rounded-lg border object-cover', className)}
    />
  )
}

function LeadPost({ post }: { post: PostCard }) {
  return (
    <article
      className={cn(
        'grid gap-6 border-b pb-10 lg:items-center',
        post.cover_image_url && 'lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]',
      )}
    >
      <div className="grid gap-4">
        {post.is_featured ? <p className="text-sm font-medium text-primary">Featured</p> : null}
        <h2 className="text-3xl font-semibold sm:text-4xl">
          <Link to="/blog/$slug" params={{ slug: post.slug }} className="hover:underline">
            {post.title}
          </Link>
        </h2>
        <p className="max-w-prose text-lg text-muted-foreground">{post.summary}</p>
        <PostMeta
          publishedAt={post.published_at}
          minutes={post.reading_minutes}
          author={post.author_name}
        />
        <TagLinks tags={post.tags} />
      </div>
      <Cover post={post} className="aspect-[4/3]" />
    </article>
  )
}

function PostItem({ post }: { post: PostCard }) {
  return (
    <article className="grid gap-3">
      <Cover post={post} className="aspect-[16/9]" />
      <h2 className="text-xl font-semibold">
        <Link to="/blog/$slug" params={{ slug: post.slug }} className="hover:underline">
          {post.title}
        </Link>
      </h2>
      <p className="text-muted-foreground">{post.summary}</p>
      <PostMeta publishedAt={post.published_at} minutes={post.reading_minutes} />
    </article>
  )
}
