import { Link } from '@tanstack/react-router'

import { formatDateTime } from '@/lib/format'

import { publishedOn } from '../format'

/** Author, date and reading time as separate items rather than one dot-joined string. */
export function PostMeta({
  publishedAt,
  minutes,
  author,
}: {
  publishedAt: string | null
  minutes: number
  author?: string
}) {
  return (
    <p className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
      {author ? <span>By {author}</span> : null}
      <time
        dateTime={publishedAt ?? undefined}
        title={publishedAt ? formatDateTime(publishedAt) : undefined}
      >
        {publishedOn(publishedAt)}
      </time>
      <span>{minutes} min read</span>
    </p>
  )
}

export function TagLinks({ tags }: { tags: string[] }) {
  if (!tags.length) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Topics">
      {tags.map((t) => (
        <li key={t}>
          <Link
            to="/blog"
            search={{ tag: t }}
            className="rounded-full border px-3 py-1 text-xs text-muted-foreground hover:border-primary hover:text-foreground"
          >
            {t}
          </Link>
        </li>
      ))}
    </ul>
  )
}
